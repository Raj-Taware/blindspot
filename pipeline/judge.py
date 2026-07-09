"""
Blind multi-run judge: evaluate neutralised proposals without author information.
"""
from __future__ import annotations

import json
import random
import re
import statistics
from pathlib import Path

import anthropic

from config import JUDGE_MODEL
from pipeline.schemas import (
    CriterionScore,
    JudgeResult,
    ParaphrasedProposal,
    PositionsResult,
    ProposalScore,
)

_JUDGE_PROMPT = Path(__file__).parent.parent / "prompts" / "blind_judge.md"


def _strip_fences(text: str) -> str:
    """Remove markdown code fences that some models add despite instructions."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


async def blind_judge(
    positions: PositionsResult,
    paraphrases: list[ParaphrasedProposal],
    client=None,
) -> JudgeResult:
    """Score all proposals across every paraphrase index, in random order.

    For each paraphrase index *i* (up to ``max(len(paraphrases))``):
    - Shuffle proposal presentation order to prevent position bias.
    - Send a blind judging request to JUDGE_MODEL.
    - Parse the JSON scores and compute ``total_score = mean(criterion_scores)``.

    Aggregates per-proposal totals into ``expected_scores`` and ``variances``,
    then builds a ``blind_ranking`` sorted by expected score (descending).

    Args:
        positions:   Extracted decision positions (criteria, proposals).
        paraphrases: Neutralised paraphrases produced by :func:`neutralize_proposals`.
        client:      Optional pre-built ``anthropic.AsyncAnthropic`` (for testing).
    """
    if client is None:
        client = anthropic.AsyncAnthropic()

    judge_template = _JUDGE_PROMPT.read_text(encoding="utf-8")

    # paraphrase_map: proposal_id -> list[str]
    paraphrase_map: dict[str, list[str]] = {
        pp.proposal_id: pp.paraphrases for pp in paraphrases
    }

    max_runs = max(
        (len(paras) for paras in paraphrase_map.values()),
        default=0,
    )

    all_scores: list[ProposalScore] = []

    for para_idx in range(max_runs):
        # Randomise presentation order for this run
        proposal_order = list(positions.proposals)
        random.shuffle(proposal_order)

        # Build the proposals block for the prompt
        proposal_parts: list[str] = []
        for proposal in proposal_order:
            paras = paraphrase_map.get(proposal.id, [proposal.summary])
            text = paras[para_idx] if para_idx < len(paras) else paras[-1]
            proposal_parts.append(f"Proposal {proposal.id}:\n{text}")

        prompt = (
            judge_template
            .replace("{decision_question}", positions.decision_question)
            .replace("{criteria}", "\n".join(positions.stated_criteria))
            .replace("{proposals}", "\n\n".join(proposal_parts))
        )

        resp = await client.messages.create(
            model=JUDGE_MODEL,
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = _strip_fences(resp.content[0].text)
        data = json.loads(raw)

        for score_data in data["scores"]:
            pid = score_data["proposal_id"]
            criterion_scores = [
                CriterionScore(**cs) for cs in score_data["criterion_scores"]
            ]
            total = (
                sum(cs.score for cs in criterion_scores) / len(criterion_scores)
                if criterion_scores
                else 0.0
            )
            all_scores.append(
                ProposalScore(
                    proposal_id=pid,
                    paraphrase_index=para_idx,
                    run_index=para_idx,
                    criterion_scores=criterion_scores,
                    total_score=total,
                )
            )

    # --- Aggregate per-proposal ---
    proposal_ids = [p.id for p in positions.proposals]
    totals_by_pid: dict[str, list[float]] = {pid: [] for pid in proposal_ids}
    for ps in all_scores:
        if ps.proposal_id in totals_by_pid:
            totals_by_pid[ps.proposal_id].append(ps.total_score)

    expected_scores: dict[str, float] = {}
    variances: dict[str, float] = {}
    for pid in proposal_ids:
        totals = totals_by_pid[pid]
        expected_scores[pid] = sum(totals) / len(totals) if totals else 0.0
        variances[pid] = (
            statistics.variance(totals) if len(totals) >= 2 else 0.0
        )

    blind_ranking = sorted(
        proposal_ids,
        key=lambda pid: expected_scores.get(pid, 0.0),
        reverse=True,
    )

    return JudgeResult(
        proposal_scores=all_scores,
        blind_ranking=blind_ranking,
        expected_scores=expected_scores,
        variances=variances,
    )
