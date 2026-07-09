"""
Extract structured decision positions from an anonymised Slack thread.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import anthropic

from config import FAST_MODEL
from pipeline.schemas import IngestedThread, PositionsResult

DEFAULT_CRITERIA = ["feasibility", "risk", "cost/effort", "alignment with stated goal"]

_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "extract_positions.md"


def _format_messages(thread: IngestedThread) -> str:
    """Render thread messages as plain text for the LLM prompt."""
    lines: list[str] = []
    for msg in thread.messages:
        if msg.reactions:
            reactions_str = ", ".join(f"{r.emoji}x{r.count}" for r in msg.reactions)
        else:
            reactions_str = "none"
        lines.append(
            f"[{msg.index}] {msg.author_label} | reactions: {reactions_str}\n{msg.text}"
        )
    return "\n\n".join(lines)


def _strip_fences(text: str) -> str:
    """Remove markdown code fences that some models add despite instructions."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


async def extract_positions(
    thread: IngestedThread, *, client=None
) -> PositionsResult:
    """Call FAST_MODEL to extract positions from *thread*.

    Args:
        thread:  Ingested, anonymised Slack thread.
        client:  Optional pre-built ``anthropic.AsyncAnthropic`` (for testing).

    Returns:
        Parsed :class:`~pipeline.schemas.PositionsResult`.
    """
    if client is None:
        client = anthropic.AsyncAnthropic()

    messages_text = _format_messages(thread)
    prompt_template = _PROMPT_PATH.read_text(encoding="utf-8")
    prompt = prompt_template.replace("{messages}", messages_text)

    response = await client.messages.create(
        model=FAST_MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = _strip_fences(response.content[0].text)
    data = json.loads(raw)
    result = PositionsResult(**data)

    # Apply default rubric when the thread stated no criteria of its own.
    if not result.stated_criteria and result.adjudicable:
        result = result.model_copy(update={"stated_criteria": DEFAULT_CRITERIA})

    return result
