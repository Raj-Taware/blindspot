import pytest
from pipeline.schemas import DivergenceResult, ContaminationSignal, PositionsResult, Proposal, ConsensusScore, JudgeResult
from ui.report import build_report_blocks


def make_divergence_result(verdict: str) -> DivergenceResult:
    return DivergenceResult(
        verdict=verdict,
        kendall_tau=-0.33 if verdict == "DIVERGENCE" else 0.9,
        divergence_score=0.67 if verdict == "DIVERGENCE" else 0.05,
        blind_ranking=["C", "B", "A"],
        consensus_ranking=["A", "B", "C"],
        narrative="Advisory narrative here.",
        contamination_signals=[
            ContaminationSignal(signal_type="authority_appeal", message_index=0, description="Experience cited.")
        ] if verdict == "DIVERGENCE" else [],
    )


def make_positions() -> PositionsResult:
    return PositionsResult(
        decision_question="Which arch?",
        stated_criteria=["feasibility", "risk"],
        proposals=[
            Proposal(id="A", author_label="P1", summary="Monolith", source_msg_indices=[0]),
            Proposal(id="B", author_label="P2", summary="Microservices", source_msg_indices=[1]),
            Proposal(id="C", author_label="P3", summary="Modular monolith", source_msg_indices=[2]),
        ],
        consensus=[
            ConsensusScore(proposal_id="A", support_score=0.85, evidence=["8 reactions"]),
            ConsensusScore(proposal_id="B", support_score=0.1, evidence=[]),
            ConsensusScore(proposal_id="C", support_score=0.05, evidence=[]),
        ],
        adjudicable=True,
    )


def make_judge_result() -> JudgeResult:
    return JudgeResult(
        proposal_scores=[],
        blind_ranking=["C", "B", "A"],
        expected_scores={"A": 5.0, "B": 7.0, "C": 8.5},
        variances={"A": 0.2, "B": 0.3, "C": 0.1},
    )


def test_divergence_report_has_required_sections():
    blocks = build_report_blocks(make_divergence_result("DIVERGENCE"), make_positions(), make_judge_result())
    combined = " ".join(str(b) for b in blocks)
    assert "DIVERGENCE" in combined
    assert "Advisory" in combined
    assert "Nothing stored" in combined


def test_agreement_report_renders():
    blocks = build_report_blocks(make_divergence_result("AGREEMENT"), make_positions(), make_judge_result())
    assert len(blocks) > 0
    combined = " ".join(str(b) for b in blocks)
    assert "AGREEMENT" in combined


def test_out_of_scope_report_renders():
    oos_result = DivergenceResult(
        verdict="OUT_OF_SCOPE",
        kendall_tau=None,
        divergence_score=None,
        blind_ranking=[],
        consensus_ranking=[],
        narrative="Thread did not contain ≥2 adjudicable proposals.",
        contamination_signals=[],
    )
    positions = PositionsResult(
        decision_question="?",
        stated_criteria=[],
        proposals=[],
        consensus=[],
        adjudicable=False,
        not_adjudicable_reason="Fewer than 2 distinct proposals.",
    )
    blocks = build_report_blocks(oos_result, positions, None)
    assert len(blocks) > 0
    combined = " ".join(str(b) for b in blocks)
    assert "OUT_OF_SCOPE" in combined


def test_no_user_ids_in_blocks():
    blocks = build_report_blocks(make_divergence_result("DIVERGENCE"), make_positions(), make_judge_result())
    combined = " ".join(str(b) for b in blocks)
    for uid in ["U_SENIOR", "U_MID", "U_QUIET"]:
        assert uid not in combined
