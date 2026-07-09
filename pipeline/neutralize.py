"""
Remove social-bias markers from proposals via paraphrase + semantic-check loop.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import anthropic

from config import FAST_MODEL, K_PARAPHRASES
from pipeline.schemas import ParaphrasedProposal, PositionsResult

_PARAPHRASE_PROMPT = Path(__file__).parent.parent / "prompts" / "paraphrase.md"
_SEMANTIC_PROMPT = Path(__file__).parent.parent / "prompts" / "semantic_check.md"


def _strip_fences(text: str) -> str:
    """Remove markdown code fences that some models add despite instructions."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


async def _create(client, prompt: str) -> str:
    """Call FAST_MODEL and return the stripped text response."""
    resp = await client.messages.create(
        model=FAST_MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    return _strip_fences(resp.content[0].text)


async def _semantic_ok(client, original: str, paraphrase: str, template: str) -> bool:
    """Return True if the paraphrase preserves all substantive claims."""
    prompt = template.replace("{original}", original).replace("{paraphrase}", paraphrase)
    raw = await _create(client, prompt)
    return json.loads(raw)["claims_preserved"]


async def neutralize_proposals(
    positions: PositionsResult,
    k: int | None = None,
    client=None,
) -> list[ParaphrasedProposal]:
    """Generate bias-neutralised paraphrases for every proposal.

    For each proposal:
    1. Ask FAST_MODEL for *k* paraphrases.
    2. Semantic-check each; if it fails, regenerate once and re-check.
       Paraphrases that fail both attempts are dropped.
    3. If fewer than 2 paraphrases survive, set ``low_confidence=True``.

    Args:
        positions: Extracted decision positions.
        k:         Number of paraphrases to request (defaults to ``K_PARAPHRASES``).
        client:    Optional pre-built ``anthropic.AsyncAnthropic`` (for testing).
    """
    if k is None:
        k = K_PARAPHRASES
    if client is None:
        client = anthropic.AsyncAnthropic()

    para_template = _PARAPHRASE_PROMPT.read_text(encoding="utf-8")
    sem_template = _SEMANTIC_PROMPT.read_text(encoding="utf-8")

    result: list[ParaphrasedProposal] = []

    for proposal in positions.proposals:
        original = proposal.summary

        # --- Step 1: generate k paraphrases ---
        para_prompt = (
            para_template
            .replace("{original}", original)
            .replace("{k}", str(k))
        )
        raw = await _create(client, para_prompt)
        candidates: list[str] = json.loads(raw)["paraphrases"]

        # --- Step 2: semantic check; retry once on failure ---
        survivors: list[str] = []
        for para in candidates:
            if await _semantic_ok(client, original, para, sem_template):
                survivors.append(para)
            else:
                # Regenerate a single replacement paraphrase and check again
                retry_prompt = (
                    para_template
                    .replace("{original}", original)
                    .replace("{k}", "1")
                )
                retry_raw = await _create(client, retry_prompt)
                retry_candidates = json.loads(retry_raw).get("paraphrases", [])
                if retry_candidates:
                    retry_para = retry_candidates[0]
                    if await _semantic_ok(client, original, retry_para, sem_template):
                        survivors.append(retry_para)
                # If retry also fails, the candidate is silently dropped

        result.append(
            ParaphrasedProposal(
                proposal_id=proposal.id,
                paraphrases=survivors,
                low_confidence=len(survivors) < 2,
            )
        )

    return result
