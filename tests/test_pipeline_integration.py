"""Full pipeline test against fixtures — ZERO Slack access required. This is M1."""
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
import pytest
from pipeline.ingest import anonymize_thread
from pipeline.positions import extract_positions
from pipeline.neutralize import neutralize_proposals
from pipeline.judge import blind_judge
from pipeline.contamination import detect_contamination
from pipeline.divergence import compute_divergence
from pipeline.schemas import DivergenceResult
from ui.report import build_report_blocks

FIXTURES_DIR = Path(__file__).parent / "fixtures"

POSITIONS_RESP = json.dumps({
    "decision_question": "Which architecture for payments service?",
    "stated_criteria": ["feasibility", "risk", "cost"],
    "proposals": [
        {"id": "A", "author_label": "P1", "summary": "Monolith-first", "source_msg_indices": [0]},
        {"id": "B", "author_label": "P2", "summary": "Service-per-domain", "source_msg_indices": [1]},
        {"id": "C", "author_label": "P3", "summary": "Modular monolith", "source_msg_indices": [2]},
    ],
    "consensus": [
        {"proposal_id": "A", "support_score": 0.85, "evidence": ["8 reactions"]},
        {"proposal_id": "B", "support_score": 0.2, "evidence": ["2 reactions"]},
        {"proposal_id": "C", "support_score": 0.1, "evidence": ["1 reaction"]},
    ],
    "adjudicable": True,
    "not_adjudicable_reason": None,
})

PARAPHRASE_RESP = json.dumps({"paraphrases": ["neutral para 1", "neutral para 2", "neutral para 3", "neutral para 4"]})
SEMANTIC_OK_RESP = json.dumps({"original_claims": ["X"], "paraphrase_claims": ["X"], "claims_preserved": True})
JUDGE_RESP = json.dumps({
    "scores": [
        {"proposal_id": "A", "criterion_scores": [
            {"criterion": "feasibility", "score": 5, "justification": "ok"},
            {"criterion": "risk", "score": 5, "justification": "ok"},
            {"criterion": "cost", "score": 5, "justification": "ok"},
        ]},
        {"proposal_id": "B", "criterion_scores": [
            {"criterion": "feasibility", "score": 7, "justification": "good"},
            {"criterion": "risk", "score": 6, "justification": "good"},
            {"criterion": "cost", "score": 6, "justification": "good"},
        ]},
        {"proposal_id": "C", "criterion_scores": [
            {"criterion": "feasibility", "score": 8, "justification": "best"},
            {"criterion": "risk", "score": 8, "justification": "best"},
            {"criterion": "cost", "score": 7, "justification": "best"},
        ]},
    ]
})
CONTAMINATION_RESP = json.dumps({
    "signals": [{"signal_type": "authority_appeal", "message_index": 0,
                 "description": "A participant cited experience as primary justification."}]
})
NARRATIVE_RESP = "Proposal C scored highest blind while consensus favored Proposal A. An authority appeal at message 0 may have influenced the thread dynamic."


def make_mock_client(responses: list[str]):
    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(side_effect=[
        MagicMock(content=[MagicMock(text=r)]) for r in responses
    ])
    return mock_client


async def test_full_pipeline_divergence_scenario():
    raw = json.loads((FIXTURES_DIR / "thread_divergence.json").read_text())
    thread = anonymize_thread(raw["channel_id"], raw["thread_ts"], raw["messages"])

    # Response sequence: 1 positions + 3×(1 paraphrase + 4 semantic) + 4 judge + 1 contamination + 1 narrative
    responses = (
        [POSITIONS_RESP]
        + [PARAPHRASE_RESP, *[SEMANTIC_OK_RESP] * 4] * 3   # 3 proposals
        + [JUDGE_RESP] * 4                                   # 4 paraphrase runs
        + [CONTAMINATION_RESP]
        + [NARRATIVE_RESP]
    )
    mock_client = make_mock_client(responses)

    positions = await extract_positions(thread, client=mock_client)
    assert positions.adjudicable

    paraphrases = await neutralize_proposals(positions, k=4, client=mock_client)
    judge = await blind_judge(positions, paraphrases, client=mock_client)
    contamination = await detect_contamination(thread, client=mock_client)
    result = await compute_divergence(positions, judge, contamination, client=mock_client)

    assert isinstance(result, DivergenceResult)
    assert result.verdict in {"DIVERGENCE", "AGREEMENT", "OUT_OF_SCOPE"}
    blocks = build_report_blocks(result, positions, judge)
    assert len(blocks) > 0

    # Zero-retention check: no Slack user IDs in any block
    for uid in thread.author_map.values():
        for block in blocks:
            assert uid not in str(block), f"User ID {uid} leaked into report block"


async def test_full_pipeline_out_of_scope_scenario():
    raw = json.loads((FIXTURES_DIR / "thread_out_of_scope.json").read_text())
    thread = anonymize_thread(raw["channel_id"], raw["thread_ts"], raw["messages"])

    oos_resp = json.dumps({
        "decision_question": "DB upgrade announcement",
        "stated_criteria": [],
        "proposals": [{"id": "A", "author_label": "P1", "summary": "Upgrade DB driver", "source_msg_indices": [0]}],
        "consensus": [{"proposal_id": "A", "support_score": 0.9, "evidence": []}],
        "adjudicable": False,
        "not_adjudicable_reason": "Only one proposal — not a decision thread.",
    })
    mock_client = make_mock_client([oos_resp])
    positions = await extract_positions(thread, client=mock_client)
    assert not positions.adjudicable

    result = DivergenceResult(
        verdict="OUT_OF_SCOPE",
        kendall_tau=None, divergence_score=None,
        blind_ranking=[], consensus_ranking=[],
        narrative=positions.not_adjudicable_reason or "Not adjudicable.",
        contamination_signals=[],
    )
    blocks = build_report_blocks(result, positions, None)
    combined = " ".join(str(b) for b in blocks)
    assert "OUT_OF_SCOPE" in combined
    assert "Nothing stored" in combined
