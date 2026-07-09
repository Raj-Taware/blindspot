"""
Tests for pipeline.neutralize.neutralize_proposals.

All HTTP calls are mocked — no real API requests are made.
asyncio_mode = auto (see pytest.ini) means no @pytest.mark.asyncio needed.
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from pipeline.neutralize import neutralize_proposals
from pipeline.schemas import ConsensusScore, ParaphrasedProposal, PositionsResult, Proposal

# ---------------------------------------------------------------------------
# Shared mock JSON payloads
# ---------------------------------------------------------------------------

MOCK_PARAPHRASE_RESP = (
    '{"paraphrases": ["neutral para 1", "neutral para 2", "neutral para 3", "neutral para 4"]}'
)
MOCK_SEMANTIC_OK = (
    '{"original_claims": ["X"], "paraphrase_claims": ["X"], "claims_preserved": true}'
)
MOCK_SEMANTIC_FAIL = (
    '{"original_claims": ["X"], "paraphrase_claims": ["Y"], "claims_preserved": false}'
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_resp(text: str) -> MagicMock:
    resp = MagicMock()
    resp.content = [MagicMock(text=text)]
    return resp


def _make_client(side_effect) -> MagicMock:
    client = MagicMock()
    client.messages.create = AsyncMock(side_effect=side_effect)
    return client


# ---------------------------------------------------------------------------
# Shared fixture data
# ---------------------------------------------------------------------------

_POSITIONS = PositionsResult(
    decision_question="Which arch?",
    stated_criteria=["speed", "cost"],
    proposals=[
        Proposal(
            id="A",
            author_label="P1",
            summary="Monolith-first, I've done this for 12 years",
            source_msg_indices=[0],
        ),
        Proposal(
            id="B",
            author_label="P3",
            summary="Modular monolith with clean domain boundaries",
            source_msg_indices=[2],
        ),
    ],
    consensus=[
        ConsensusScore(proposal_id="A", support_score=0.85, evidence=["8 reactions"]),
        ConsensusScore(proposal_id="B", support_score=0.1, evidence=["1 reaction"]),
    ],
    adjudicable=True,
)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_neutralize_returns_paraphrased_proposals():
    """Happy path: 2 proposals × 4 paraphrases, all semantic checks pass."""
    # Call sequence per proposal:
    #   [0] paraphrase call  → 4 candidates
    #   [1-4] semantic checks → all OK
    # Same pattern for proposal B → 10 calls total.
    client = _make_client(
        side_effect=[
            # Proposal A
            _make_resp(MOCK_PARAPHRASE_RESP),
            _make_resp(MOCK_SEMANTIC_OK),
            _make_resp(MOCK_SEMANTIC_OK),
            _make_resp(MOCK_SEMANTIC_OK),
            _make_resp(MOCK_SEMANTIC_OK),
            # Proposal B
            _make_resp(MOCK_PARAPHRASE_RESP),
            _make_resp(MOCK_SEMANTIC_OK),
            _make_resp(MOCK_SEMANTIC_OK),
            _make_resp(MOCK_SEMANTIC_OK),
            _make_resp(MOCK_SEMANTIC_OK),
        ]
    )

    result = await neutralize_proposals(_POSITIONS, k=4, client=client)

    assert len(result) == 2
    for pp in result:
        assert isinstance(pp, ParaphrasedProposal)
        assert len(pp.paraphrases) >= 2
        assert pp.low_confidence is False


async def test_neutralize_flags_low_confidence_when_paraphrases_fail_semantic():
    """When every semantic check fails, survivors < 2 → low_confidence=True."""

    async def _smart_mock(*args, **kwargs):
        # Distinguish paraphrase calls (contain "Original proposal:") from
        # semantic-check calls (contain "Original:" without "proposal:").
        content = kwargs["messages"][0]["content"]
        if "Original proposal:" in content:
            return _make_resp(MOCK_PARAPHRASE_RESP)
        return _make_resp(MOCK_SEMANTIC_FAIL)

    client = MagicMock()
    client.messages.create = _smart_mock

    result = await neutralize_proposals(_POSITIONS, k=4, client=client)

    # All paraphrases for both proposals fail → low_confidence everywhere
    assert result[0].low_confidence is True
    assert result[1].low_confidence is True
