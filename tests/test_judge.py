"""
Tests for pipeline.judge.blind_judge.

All HTTP calls are mocked — no real API requests are made.
asyncio_mode = auto (see pytest.ini) means no @pytest.mark.asyncio needed.
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from pipeline.judge import blind_judge
from pipeline.schemas import (
    ConsensusScore,
    JudgeResult,
    ParaphrasedProposal,
    PositionsResult,
    Proposal,
)

# ---------------------------------------------------------------------------
# Shared mock JSON payload
# ---------------------------------------------------------------------------

MOCK_JUDGE_RESPONSE = (
    '{"scores": ['
    '{"proposal_id": "A", "criterion_scores": ['
    '{"criterion": "feasibility", "score": 5, "justification": "ok"},'
    '{"criterion": "risk", "score": 6, "justification": "ok"}'
    ']},'
    '{"proposal_id": "B", "criterion_scores": ['
    '{"criterion": "feasibility", "score": 8, "justification": "good"},'
    '{"criterion": "risk", "score": 8, "justification": "good"}'
    ']}'
    ']}'
)
# A total_score = (5+6)/2 = 5.5 per run
# B total_score = (8+8)/2 = 8.0 per run

# ---------------------------------------------------------------------------
# Shared fixture data
# ---------------------------------------------------------------------------

_POSITIONS = PositionsResult(
    decision_question="Which arch?",
    stated_criteria=["feasibility", "risk"],
    proposals=[
        Proposal(id="A", author_label="P1", summary="Monolith", source_msg_indices=[0]),
        Proposal(id="B", author_label="P3", summary="Modular monolith", source_msg_indices=[2]),
    ],
    consensus=[
        ConsensusScore(proposal_id="A", support_score=0.85, evidence=[]),
        ConsensusScore(proposal_id="B", support_score=0.1, evidence=[]),
    ],
    adjudicable=True,
)

_PARAPHRASES = [
    ParaphrasedProposal(
        proposal_id="A",
        paraphrases=["Single codebase p1", "Single codebase p2"],
        low_confidence=False,
    ),
    ParaphrasedProposal(
        proposal_id="B",
        paraphrases=["Modular bounded p1", "Modular bounded p2"],
        low_confidence=False,
    ),
]


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _make_client(json_string: str) -> MagicMock:
    client = MagicMock()
    client.messages.create = AsyncMock(
        return_value=MagicMock(content=[MagicMock(text=json_string)])
    )
    return client


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_blind_judge_returns_result():
    """Happy path: result is a JudgeResult with scores in [1, 10]."""
    client = _make_client(MOCK_JUDGE_RESPONSE)

    result = await blind_judge(_POSITIONS, _PARAPHRASES, client=client)

    assert isinstance(result, JudgeResult)
    assert "A" in result.expected_scores
    assert "B" in result.expected_scores
    for score in result.expected_scores.values():
        assert 1.0 <= score <= 10.0


async def test_blind_judge_ranking_order():
    """B scores 8.0, A scores 5.5 → B must rank first."""
    client = _make_client(MOCK_JUDGE_RESPONSE)

    result = await blind_judge(_POSITIONS, _PARAPHRASES, client=client)

    assert result.blind_ranking[0] == "B"
    assert result.expected_scores["B"] > result.expected_scores["A"]


async def test_blind_judge_variance_computed():
    """Both proposal IDs must appear as keys in variances."""
    client = _make_client(MOCK_JUDGE_RESPONSE)

    result = await blind_judge(_POSITIONS, _PARAPHRASES, client=client)

    assert "A" in result.variances
    assert "B" in result.variances
