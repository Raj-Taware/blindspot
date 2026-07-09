import pytest
from unittest.mock import AsyncMock, MagicMock
from pipeline.divergence import compute_divergence, kendall_tau
from pipeline.schemas import (
    PositionsResult, Proposal, ConsensusScore, JudgeResult,
    ContaminationSignal, DivergenceResult
)


def test_kendall_tau_identical_rankings():
    assert kendall_tau(["A", "B", "C"], ["A", "B", "C"]) == pytest.approx(1.0)


def test_kendall_tau_reversed_rankings():
    assert kendall_tau(["A", "B", "C"], ["C", "B", "A"]) == pytest.approx(-1.0)


def test_kendall_tau_partial_agreement():
    tau = kendall_tau(["A", "B", "C"], ["A", "C", "B"])
    assert 0.0 < tau < 1.0


def make_positions_diverged():
    return PositionsResult(
        decision_question="Which arch?",
        stated_criteria=["feasibility", "risk"],
        proposals=[
            Proposal(id="A", author_label="P1", summary="Monolith", source_msg_indices=[0]),
            Proposal(id="B", author_label="P2", summary="Microservices", source_msg_indices=[1]),
            Proposal(id="C", author_label="P3", summary="Modular monolith", source_msg_indices=[2]),
        ],
        consensus=[
            ConsensusScore(proposal_id="A", support_score=0.85, evidence=[]),
            ConsensusScore(proposal_id="B", support_score=0.1, evidence=[]),
            ConsensusScore(proposal_id="C", support_score=0.05, evidence=[]),
        ],
        adjudicable=True,
    )


MOCK_NARRATIVE = "The blind evaluation ranked proposals differently than thread consensus."


async def test_divergence_verdict_divergence():
    positions = make_positions_diverged()
    judge = JudgeResult(
        proposal_scores=[],
        blind_ranking=["C", "B", "A"],
        expected_scores={"A": 5.0, "B": 7.0, "C": 8.5},
        variances={"A": 0.2, "B": 0.3, "C": 0.1},
    )
    contamination = [ContaminationSignal(signal_type="authority_appeal", message_index=0, description="Experience cited")]
    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=MagicMock(
        content=[MagicMock(text=MOCK_NARRATIVE)]
    ))
    result = await compute_divergence(positions, judge, contamination, client=mock_client)
    assert result.verdict == "DIVERGENCE"
    assert result.kendall_tau is not None
    assert result.kendall_tau < 0.5


async def test_divergence_verdict_agreement():
    positions = make_positions_diverged()
    judge = JudgeResult(
        proposal_scores=[],
        blind_ranking=["A", "B", "C"],
        expected_scores={"A": 8.5, "B": 7.0, "C": 5.0},
        variances={"A": 0.1, "B": 0.2, "C": 0.3},
    )
    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=MagicMock(
        content=[MagicMock(text="Consensus appears merit-driven.")]
    ))
    result = await compute_divergence(positions, judge, [], client=mock_client)
    assert result.verdict == "AGREEMENT"
    assert result.kendall_tau == pytest.approx(1.0)
