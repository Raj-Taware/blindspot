"""
Blindspot Slack app — Socket Mode entry point.
Thread fetch → pipeline → ephemeral report. Zero retention.
"""
from __future__ import annotations
import asyncio
import re
import logging
from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
import anthropic

import config
from pipeline.ingest import anonymize_thread, parse_permalink
from pipeline.positions import extract_positions
from pipeline.neutralize import neutralize_proposals
from pipeline.judge import blind_judge
from pipeline.contamination import detect_contamination
from pipeline.divergence import compute_divergence
from pipeline.schemas import DivergenceResult
from ui.report import build_report_blocks

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = AsyncApp(token=config.SLACK_BOT_TOKEN)
_anthropic_client = anthropic.AsyncAnthropic()

PERMALINK_RE = re.compile(r"https://\S+\.slack\.com/archives/[A-Z0-9]+/p\d+")


async def _run_pipeline(channel_id: str, thread_ts: str, slack_client) -> tuple[list[dict], DivergenceResult | None]:
    """Fetch thread and run full pipeline. No data written to disk."""
    resp = await slack_client.conversations_replies(channel=channel_id, ts=thread_ts)
    raw_messages = resp.get("messages", [])
    if not raw_messages:
        return [{"type": "section", "text": {"type": "mrkdwn", "text": "Could not fetch thread messages."}}], None

    thread = anonymize_thread(channel_id, thread_ts, raw_messages)
    logger.info("pipeline_start thread_ts=%s msgs=%d", thread_ts, len(thread.messages))

    positions = await extract_positions(thread, client=_anthropic_client)
    if not positions.adjudicable:
        result = DivergenceResult(
            verdict="OUT_OF_SCOPE", kendall_tau=None, divergence_score=None,
            blind_ranking=[], consensus_ranking=[],
            narrative=positions.not_adjudicable_reason or "Thread lacks ≥2 adjudicable proposals.",
            contamination_signals=[],
        )
        return build_report_blocks(result, positions, None), result

    paraphrases = await neutralize_proposals(positions, client=_anthropic_client)
    judge = await blind_judge(positions, paraphrases, client=_anthropic_client)
    contamination = await detect_contamination(thread, client=_anthropic_client)
    default_criteria = len(positions.stated_criteria) > 0 and all(
        c in ["feasibility", "risk", "cost/effort", "alignment with stated goal"]
        for c in positions.stated_criteria
    )
    result = await compute_divergence(
        positions, judge, contamination,
        client=_anthropic_client, default_criteria_used=default_criteria
    )
    blocks = build_report_blocks(result, positions, judge)
    logger.info("pipeline_done verdict=%s tau=%s", result.verdict, result.kendall_tau)
    return blocks, result


# Assistant middleware
from slack_bolt.async_app import AsyncAssistant

assistant = AsyncAssistant()


@assistant.thread_started
async def handle_thread_started(save_thread_context, set_suggested_prompts, set_status):
    await set_suggested_prompts(prompts=[
        {"title": "Review a thread", "message": "Review this decision thread: <paste a Slack permalink>"},
        {"title": "What is Blindspot?", "message": "What does Blindspot do?"},
    ])


@assistant.user_message
async def handle_user_message(message, say, set_status, client, context):
    text = message.get("text", "")

    if text.strip().lower() in {"what is blindspot?", "help", "what does blindspot do?"}:
        await say(
            "Blindspot gives your team a blind second opinion on decision threads. "
            "It strips author identity, paraphrases proposals, scores them with an LLM judge, "
            "then compares blind merit scores against your thread's social consensus.\n\n"
            "To use: paste a Slack thread permalink or open a thread and say 'review this'."
        )
        return

    await set_status("is thinking...")

    channel_id = context.get("channel_id")
    thread_ts = context.get("thread_ts")

    match = PERMALINK_RE.search(text)
    if match:
        try:
            channel_id, thread_ts = parse_permalink(match.group(0))
        except ValueError as e:
            await say(f"Couldn't parse that permalink: {e}")
            return

    if not channel_id or not thread_ts:
        await say(
            "Please paste a Slack thread permalink "
            "(e.g., `https://workspace.slack.com/archives/C.../p...`) "
            "or open a thread and say 'review this'."
        )
        return

    await set_status("analyzing thread...")
    try:
        blocks, _ = await _run_pipeline(channel_id, thread_ts, client)
    except Exception as e:
        logger.error("pipeline_error type=%s", type(e).__name__)
        await say(f"Analysis failed: {type(e).__name__}. Please check the logs.")
        return

    await say(blocks=blocks, text="Blindspot analysis complete.")


app.use(assistant)


@app.event("app_context_changed")
async def handle_context_changed(event, context):
    entities = event.get("context", {}).get("entities", [])
    for entity in entities:
        if entity.get("type") == "slack#/types/message_ts":
            context["thread_ts"] = entity["value"]
        elif entity.get("type") == "slack#/types/channel_id":
            context["channel_id"] = entity["value"]


@app.command("/blindspot")
async def handle_slash(ack, respond, command, client):
    await ack()
    text = command.get("text", "").strip()
    match = PERMALINK_RE.search(text)
    if not match:
        await respond("Usage: `/blindspot <slack-thread-permalink>`", response_type="ephemeral")
        return

    try:
        channel_id, thread_ts = parse_permalink(match.group(0))
    except ValueError as e:
        await respond(f"Invalid permalink: {e}", response_type="ephemeral")
        return

    await respond("Analyzing thread...", response_type="ephemeral")
    blocks, _ = await _run_pipeline(channel_id, thread_ts, client)
    await respond(blocks=blocks, response_type="ephemeral")


if __name__ == "__main__":
    async def main():
        handler = AsyncSocketModeHandler(app, config.SLACK_APP_TOKEN)
        await handler.start_async()

    asyncio.run(main())
