from __future__ import annotations
from pipeline.schemas import DivergenceResult, PositionsResult, JudgeResult

VERDICT_EMOJI = {
    "DIVERGENCE": ":warning:",
    "AGREEMENT": ":white_check_mark:",
    "OUT_OF_SCOPE": ":no_entry_sign:",
}

FOOTER_TEXT = "_Advisory second opinion. Nothing stored. Blindspot does not decide — you do._"


def _section(text: str) -> dict:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def _divider() -> dict:
    return {"type": "divider"}


def _header(text: str) -> dict:
    return {"type": "header", "text": {"type": "plain_text", "text": text}}


def build_report_blocks(
    result: DivergenceResult,
    positions: PositionsResult,
    judge: JudgeResult | None,
) -> list[dict]:
    emoji = VERDICT_EMOJI.get(result.verdict, ":mag:")
    blocks: list[dict] = []

    blocks.append(_header(f"{emoji} Blindspot: {result.verdict}"))
    blocks.append(_divider())

    if result.verdict == "OUT_OF_SCOPE":
        blocks.append(_section(f"*Out of scope*\n{result.narrative}"))
        if positions.not_adjudicable_reason:
            blocks.append(_section(f"_Reason: {positions.not_adjudicable_reason}_"))
        blocks.append(_divider())
        blocks.append(_section(FOOTER_TEXT))
        return blocks

    blocks.append(_section(f"*Analysis*\n{result.narrative}"))
    blocks.append(_divider())

    blind_str = " > ".join(result.blind_ranking) if result.blind_ranking else "N/A"
    consensus_str = " > ".join(result.consensus_ranking) if result.consensus_ranking else "N/A"
    if result.kendall_tau is not None:
        tau_str = f"{result.kendall_tau:.2f}"
        score_str = f"{result.divergence_score:.2f}" if result.divergence_score is not None else "N/A"
        ranking_text = (
            f"*Blind ranking:* {blind_str}\n"
            f"*Consensus ranking:* {consensus_str}\n"
            f"_Kendall τ = {tau_str} | Divergence score = {score_str}_"
        )
    else:
        ranking_text = f"*Blind ranking:* {blind_str}\n*Consensus ranking:* {consensus_str}"
    blocks.append(_section(ranking_text))

    if judge and positions.proposals:
        blocks.append(_divider())
        blocks.append(_section("*Per-proposal merit (blind)*"))
        for proposal in positions.proposals:
            pid = proposal.id
            e_score = judge.expected_scores.get(pid)
            variance = judge.variances.get(pid)
            blind_rank = (result.blind_ranking.index(pid) + 1) if pid in result.blind_ranking else "?"
            consensus_score = next(
                (c.support_score for c in positions.consensus if c.proposal_id == pid), None
            )
            score_line = f"Blind E[score]: {e_score:.2f} ± {variance:.2f}" if e_score is not None else ""
            consensus_line = f"Consensus support: {consensus_score:.0%}" if consensus_score is not None else ""
            blocks.append(_section(
                f"*Proposal {pid}* (blind rank #{blind_rank})\n"
                f"_{proposal.summary}_\n"
                f"{score_line}   {consensus_line}"
            ))

    if result.contamination_signals:
        blocks.append(_divider())
        blocks.append(_section("*Thread dynamics detected*"))
        for signal in result.contamination_signals:
            blocks.append(_section(
                f":small_orange_diamond: *{signal.signal_type}* at message {signal.message_index}\n"
                f"_{signal.description}_"
            ))

    blocks.append(_divider())
    blocks.append(_section(FOOTER_TEXT))
    return blocks
