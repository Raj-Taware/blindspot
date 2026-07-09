"""
Contamination detector. Detects message-level social dynamics.
Output sanitized via deny-list: no user names or @-mentions in descriptions.
"""
from __future__ import annotations
import json
import re
from pathlib import Path

from config import JUDGE_MODEL
from pipeline.schemas import ContaminationSignal, IngestedThread

_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


def _sanitize_description(description: str, known_ids: set[str]) -> str:
    """Replace @-mentions, Slack user ID patterns, and known IDs with [a participant]."""
    # Replace @\S+ patterns
    description = re.sub(r"@\S+", "[a participant]", description)
    # Replace bare Slack user ID patterns like U_SENIOR, UABC123, etc.
    description = re.sub(r"\bU[A-Z0-9]{5,}\b", "[a participant]", description)
    # Replace any known Slack user IDs (from author_map values)
    for uid in known_ids:
        if uid:
            description = description.replace(uid, "[a participant]")
    return description


def _format_messages_with_labels(thread: IngestedThread) -> str:
    """Format each message as: [msg {index}] {author_label} ({reactions}): {text}"""
    lines = []
    for msg in thread.messages:
        if msg.reactions:
            reactions_str = ", ".join(
                f"{r.emoji}×{r.count}" for r in msg.reactions
            )
        else:
            reactions_str = "no reactions"
        lines.append(
            f"[msg {msg.index}] {msg.author_label} ({reactions_str}): {msg.text}"
        )
    return "\n".join(lines)


async def detect_contamination(
    thread: IngestedThread, client=None
) -> list[ContaminationSignal]:
    """Detect social contamination signals in a thread using the judge model."""
    prompt_template = (_PROMPTS_DIR / "contamination.md").read_text(encoding="utf-8")
    formatted_messages = _format_messages_with_labels(thread)
    prompt = prompt_template.replace("{messages_with_names}", formatted_messages)

    if client is None:
        import anthropic  # lazy import — only needed when not mocked
        client = anthropic.AsyncAnthropic()

    response = await client.messages.create(
        model=JUDGE_MODEL,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )

    raw_text = response.content[0].text.strip()

    # Strip markdown fences if present
    raw_text = re.sub(r"^```[a-zA-Z]*\n?", "", raw_text)
    raw_text = re.sub(r"\n?```$", "", raw_text)
    raw_text = raw_text.strip()

    data = json.loads(raw_text)
    known_ids = set(thread.author_map.values())

    signals: list[ContaminationSignal] = []
    for item in data.get("signals", []):
        sanitized_desc = _sanitize_description(item["description"], known_ids)
        signals.append(
            ContaminationSignal(
                signal_type=item["signal_type"],
                message_index=item["message_index"],
                description=sanitized_desc,
            )
        )

    return signals
