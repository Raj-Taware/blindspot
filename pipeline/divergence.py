from __future__ import annotations
from pathlib import Path
from pipeline.schemas import (
    PositionsResult, JudgeResult, ContaminationSignal, DivergenceResult, Verdict
)

_NARRATIVE_PROMPT = Path(__file__).parent.parent / "prompts" / "divergence_narrative.md"

import config

DIVERGENCE_THRESHOLD = 0.4
AGREEMENT_THRESHOLD = 0.7


def kendall_tau(ranking_a: list[str], ranking_b: list[str]) -> float:
    """Compute Kendall tau between two ranked lists of the same items."""
    n = len(ranking_a)
    if n < 2:
        return 1.0
    rank_b: dict[str, int] = {item: idx for idx, item in enumerate(ranking_b)}
    concordant = discordant = 0
    for i in range(n):
        for j in range(i + 1, n):
            diff_b = rank_b[ranking_a[j]] - rank_b[ranking_a[i]]
            if diff_b > 0:
                concordant += 1
            elif diff_b < 0:
                discordant += 1
    total_pairs = n * (n - 1) // 2
    if total_pairs == 0:
        return 1.0
    return (concordant - discordant) / total_pairs


async def compute_divergence(
    positions: PositionsResult,
    judge: JudgeResult,
    contamination: list[ContaminationSignal],
    client=None,
    default_criteria_used: bool = False,
) -> DivergenceResult:
    if client is None:
        import anthropic
        client = anthropic.AsyncAnthropic()

    consensus_ranking = sorted(
        [c.proposal_id for c in positions.consensus],
        key=lambda pid: next(c.support_score for c in positions.consensus if c.proposal_id == pid),
        reverse=True,
    )
    blind_ranking = judge.blind_ranking
    tau = kendall_tau(blind_ranking, consensus_ranking)

    verdict: Verdict = "AGREEMENT" if tau >= AGREEMENT_THRESHOLD else "DIVERGENCE"
    divergence_score = 1.0 - (tau + 1) / 2

    score_table_lines = []
    for pid in blind_ranking:
        e = judge.expected_scores.get(pid, 0.0)
        v = judge.variances.get(pid, 0.0)
        score_table_lines.append(f"  Proposal {pid}: E[score]={e:.2f} ± {v:.2f}")
    score_table = "\n".join(score_table_lines)

    contamination_text = "\n".join(
        f"  [msg {s.message_index}] {s.signal_type}: {s.description}" for s in contamination
    ) or "  None detected."

    template = _NARRATIVE_PROMPT.read_text()
    user_content = (
        template
        .replace("{verdict}", verdict)
        .replace("{kendall_tau}", f"{tau:.3f}")
        .replace("{divergence_score}", f"{divergence_score:.3f}")
        .replace("{blind_ranking}", ", ".join(blind_ranking))
        .replace("{consensus_ranking}", ", ".join(consensus_ranking))
        .replace("{score_table}", score_table)
        .replace("{contamination_signals}", contamination_text)
        .replace("{default_criteria_used}", str(default_criteria_used))
    )
    response = await client.messages.create(
        model=config.JUDGE_MODEL,
        max_tokens=512,
        messages=[{"role": "user", "content": user_content}],
    )
    narrative = response.content[0].text.strip()

    return DivergenceResult(
        verdict=verdict,
        kendall_tau=tau,
        divergence_score=divergence_score,
        blind_ranking=blind_ranking,
        consensus_ranking=consensus_ranking,
        narrative=narrative,
        contamination_signals=contamination,
    )
