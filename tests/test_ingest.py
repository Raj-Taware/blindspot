import json
from pathlib import Path
import pytest
from pipeline.ingest import anonymize_thread, parse_permalink

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_anonymize_strips_real_ids():
    raw = json.loads((FIXTURES_DIR / "thread_divergence.json").read_text())
    thread = anonymize_thread(raw["channel_id"], raw["thread_ts"], raw["messages"])
    real_ids = list(raw["author_map"].values())
    for msg in thread.messages:
        assert msg.author_label.startswith("P"), f"Label not anonymized: {msg.author_label}"
        for uid in real_ids:
            assert uid not in msg.text


def test_author_map_is_invertible():
    raw = json.loads((FIXTURES_DIR / "thread_divergence.json").read_text())
    thread = anonymize_thread(raw["channel_id"], raw["thread_ts"], raw["messages"])
    assert len(set(thread.author_map.values())) == len(thread.author_map)


def test_parse_permalink_extracts_channel_ts():
    url = "https://workspace.slack.com/archives/C12345/p1700000001000100"
    channel_id, thread_ts = parse_permalink(url)
    assert channel_id == "C12345"
    assert thread_ts == "1700000001.000100"


def test_parse_permalink_invalid_raises():
    with pytest.raises(ValueError, match="Invalid Slack permalink"):
        parse_permalink("https://example.com/not-slack")


def test_message_count_preserved():
    raw = json.loads((FIXTURES_DIR / "thread_divergence.json").read_text())
    thread = anonymize_thread(raw["channel_id"], raw["thread_ts"], raw["messages"])
    assert len(thread.messages) == len(raw["messages"])


def test_reactions_preserved():
    raw = json.loads((FIXTURES_DIR / "thread_divergence.json").read_text())
    thread = anonymize_thread(raw["channel_id"], raw["thread_ts"], raw["messages"])
    assert thread.messages[0].reactions[0].emoji == "thumbsup"
    assert thread.messages[0].reactions[0].count == 8
