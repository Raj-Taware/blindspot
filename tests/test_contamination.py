"""Tests for the contamination detector."""
from __future__ import annotations
import pytest
from unittest.mock import AsyncMock, MagicMock

from pipeline.contamination import detect_contamination


MOCK_RESPONSE_JSON = (
    '{"signals": ['
    '{"signal_type": "authority_appeal", "message_index": 0, '
    '"description": "A participant invoked their years of experience as primary justification rather than technical reasoning."}, '
    '{"signal_type": "pile_on", "message_index": 3, '
    '"description": "A participant expressed agreement without adding new technical reasoning."}'
    ']}'
)


def _make_mock_client(response_text: str):
    """Build an AsyncAnthropic-shaped mock that returns response_text."""
    content_block = MagicMock()
    content_block.text = response_text

    message = MagicMock()
    message.content = [content_block]

    mock_create = AsyncMock(return_value=message)

    mock_messages = MagicMock()
    mock_messages.create = mock_create

    mock_client = MagicMock()
    mock_client.messages = mock_messages

    return mock_client


@pytest.mark.asyncio
async def test_detect_contamination_returns_signals(thread_divergence):
    client = _make_mock_client(MOCK_RESPONSE_JSON)
    signals = await detect_contamination(thread_divergence, client=client)

    assert len(signals) == 2
    assert signals[0].signal_type == "authority_appeal"


@pytest.mark.asyncio
async def test_contamination_output_has_no_usernames(thread_divergence):
    client = _make_mock_client(MOCK_RESPONSE_JSON)
    signals = await detect_contamination(thread_divergence, client=client)

    real_ids = set(thread_divergence.author_map.values())
    for signal in signals:
        assert "@" not in signal.description, (
            f"@ found in description: {signal.description!r}"
        )
        for uid in real_ids:
            assert uid not in signal.description, (
                f"User ID {uid!r} found in description: {signal.description!r}"
            )


@pytest.mark.asyncio
async def test_contamination_strips_leaked_usernames(thread_divergence):
    leaked_response = (
        '{"signals": ['
        '{"signal_type": "authority_appeal", "message_index": 0, '
        '"description": "@U_SENIOR invoked their experience."}'
        ']}'
    )
    client = _make_mock_client(leaked_response)
    signals = await detect_contamination(thread_divergence, client=client)

    assert len(signals) == 1
    desc = signals[0].description
    assert "@" not in desc, f"@ still present in description: {desc!r}"
    assert "U_SENIOR" not in desc, f"U_SENIOR still present in description: {desc!r}"
