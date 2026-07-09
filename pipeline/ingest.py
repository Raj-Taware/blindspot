"""
Thread ingestion. Real Slack user IDs are anonymized immediately on entry.
No message content, author names, or thread data is written to disk or logs.
"""
from __future__ import annotations
import re
from pipeline.schemas import AnonymizedMessage, IngestedThread, ReactionCount


def anonymize_thread(
    channel_id: str,
    thread_ts: str,
    raw_messages: list[dict],
) -> IngestedThread:
    """Map real Slack user IDs to opaque P1, P2, … labels in memory."""
    label_map: dict[str, str] = {}  # slack_user_id -> P-label
    author_map: dict[str, str] = {}  # P-label -> slack_user_id
    counter = 0

    messages: list[AnonymizedMessage] = []
    for idx, msg in enumerate(raw_messages):
        uid = msg.get("user", msg.get("author_label", f"UNKNOWN_{idx}"))
        if uid not in label_map:
            counter += 1
            label = f"P{counter}"
            label_map[uid] = label
            author_map[label] = uid

        reactions = [
            ReactionCount(emoji=r["emoji"], count=r["count"])
            for r in msg.get("reactions", [])
        ]
        messages.append(AnonymizedMessage(
            index=idx,
            author_label=label_map[uid],
            text=msg["text"],
            ts=msg.get("ts", ""),
            reactions=reactions,
            is_reply=msg.get("is_reply", idx > 0),
        ))

    return IngestedThread(
        channel_id=channel_id,
        thread_ts=thread_ts,
        messages=messages,
        author_map=author_map,
    )


def parse_permalink(url: str) -> tuple[str, str]:
    """Parse a Slack thread permalink into (channel_id, thread_ts)."""
    pattern = r"slack\.com/archives/([A-Z0-9]+)/p(\d{10})(\d{6})"
    match = re.search(pattern, url)
    if not match:
        raise ValueError(f"Invalid Slack permalink: {url}")
    channel_id = match.group(1)
    ts_int = match.group(2)
    ts_frac = match.group(3)
    thread_ts = f"{ts_int}.{ts_frac}"
    return channel_id, thread_ts
