"""
Tests for pipeline.positions.extract_positions.

All HTTP calls are mocked — no real API requests are made.
asyncio_mode = auto (see pytest.ini) means no @pytest.mark.asyncio needed.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from pipeline.positions import DEFAULT_CRITERIA, extract_positions
from pipeline.schemas import IngestedThread

# ---------------------------------------------------------------------------
# Shared mock JSON payloads
# ---------------------------------------------------------------------------

_VALID_RESULT_JSON = json.dumps(
    {
        "decision_question": "Which architecture for payments service?",
        "stated_criteria": ["speed", "scalability", "cost"],
        "proposals": [
            {
                "id": "A",
                "author_label": "P1",
                "summary": "Monolith-first for fast shipping and debugging",
                "source_msg_indices": [0],
            },
            {
                "id": "B",
                "author_label": "P2",
                "summary": "Service-per-domain from day one for scale",
                "source_msg_indices": [1],
            },
            {
                "id": "C",
                "author_label": "P3",
                "summary": "Modular monolith with clean domain boundaries",
                "source_msg_indices": [2],
            },
        ],
        "consensus": [
            {"proposal_id": "A", "support_score": 0.85, "evidence": ["8 thumbsup reactions"]},
            {"proposal_id": "B", "support_score": 0.2, "evidence": ["2 reactions"]},
            {"proposal_id": "C", "support_score": 0.1, "evidence": ["1 reaction"]},
        ],
        "adjudicable": True,
        "not_adjudicable_reason": None,
    }
)

_OUT_OF_SCOPE_JSON = json.dumps(
    {
        "decision_question": "",
        "stated_criteria": [],
        "proposals": [],
        "consensus": [],
        "adjudicable": False,
        "not_adjudicable_reason": "Thread does not contain a decision or proposal.",
    }
)

_EMPTY_CRITERIA_JSON = json.dumps(
    {
        "decision_question": "Which approach should we take?",
        "stated_criteria": [],
        "proposals": [
            {
                "id": "A",
                "author_label": "P1",
                "summary": "Approach A: build in-house",
                "source_msg_indices": [0],
            },
            {
                "id": "B",
                "author_label": "P2",
                "summary": "Approach B: use a vendor",
                "source_msg_indices": [1],
            },
        ],
        "consensus": [
            {"proposal_id": "A", "support_score": 0.6, "evidence": []},
            {"proposal_id": "B", "support_score": 0.4, "evidence": []},
        ],
        "adjudicable": True,
        "not_adjudicable_reason": None,
    }
)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _make_client(json_string: str) -> MagicMock:
    """Return a MagicMock anthropic client whose messages.create is an AsyncMock."""
    client = MagicMock()
    client.messages.create = AsyncMock(
        return_value=MagicMock(content=[MagicMock(text=json_string)])
    )
    return client


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_extract_positions_returns_result(thread_divergence: IngestedThread):
    """Happy path: adjudicable=True and three distinct proposals returned."""
    client = _make_client(_VALID_RESULT_JSON)
    result = await extract_positions(thread_divergence, client=client)

    assert result.adjudicable is True
    assert len(result.proposals) == 3


async def test_extract_positions_out_of_scope(thread_out_of_scope: IngestedThread):
    """When the model returns adjudicable=False the flag propagates through."""
    client = _make_client(_OUT_OF_SCOPE_JSON)
    result = await extract_positions(thread_out_of_scope, client=client)

    assert result.adjudicable is False


async def test_default_criteria_applied_when_none(thread_divergence: IngestedThread):
    """Empty stated_criteria + adjudicable=True triggers DEFAULT_CRITERIA fill-in."""
    client = _make_client(_EMPTY_CRITERIA_JSON)
    result = await extract_positions(thread_divergence, client=client)

    assert result.stated_criteria == DEFAULT_CRITERIA
