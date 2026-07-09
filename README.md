# Blindspot

> A Slack agent that gives teams a blind second opinion on decision threads.

## What it does

Blindspot strips author identity from competing proposals in a Slack thread, paraphrases them into neutral language, and scores them with an LLM judge. It then compares the blind merit ranking against the thread's observed social consensus — and reports where they diverge.

## Why it matters

Social bias corrupts decision quality: authority appeals, reaction cascades, and competitive framing silently skew how proposals are perceived. Blindspot's methodology — paraphrase neutralization + E[score] aggregation across randomized runs — is ported from EMNLP 2026 research on framing contamination in LLM judges.

## Architecture

```
Slack thread
  → ingest (author anonymization: real IDs → P1, P2, …)
  → positions (extract proposals + consensus scores)
  → neutralize (K-paraphrase, semantic preservation check)
  → blind judge (randomized order, E[score] aggregation)
  → contamination (message-level dynamics, deny-list sanitized)
  → divergence (Kendall τ, verdict)
  → Block Kit report (private, ephemeral)
```

## Verdicts

| Verdict | Meaning |
|---|---|
| `DIVERGENCE` | Blind merit ranking differs from social consensus |
| `AGREEMENT` | Consensus appears merit-driven |
| `OUT_OF_SCOPE` | Thread lacks ≥2 adjudicable proposals |

## Setup

```bash
cp .env.example .env
# Fill in: SLACK_BOT_TOKEN, SLACK_APP_TOKEN, ANTHROPIC_API_KEY
pip install -r requirements.txt
python app.py
```

## Required Slack scopes

```
assistant:write
chat:write
search:read.public
search:read.files
search:read.users
channels:history
groups:history
im:history
```

App manifest must include `"agent_view"` feature flag to receive `app_context_changed` events.

## Running tests (no Slack or API keys needed)

```bash
pytest tests/ -v
# 28 tests, all offline against synthetic fixtures
```

## Privacy

**Zero retention.** No message content, author names, or thread data is written to disk, database, or logs. In-memory only, discarded after the report posts. Logs contain only: timing, token counts, error types.

## Demo scenarios

See [`demo/seed_threads.md`](demo/seed_threads.md) for the three staging scripts.

**Invariance test** (the proof shot):
```bash
python demo/invariance.py
```
Runs the blind judge on identical proposal text attributed to two different identities. Scores should be statistically indistinguishable.

## Methodology

1. **Author anonymization** — real Slack user IDs mapped to opaque P1, P2, … labels on ingestion.
2. **K-paraphrase neutralization** — seniority markers, assertive/hedging style, and competitive framing stripped; substantive claims verified via semantic check.
3. **Position randomization** — proposal order shuffled per judge run to control order effects.
4. **E[score] aggregation** — final score = mean across K paraphrase runs; variance reported as confidence signal.
5. **Kendall τ** — rank correlation between blind ranking and consensus ranking; threshold-based verdict.

*Methodology based on EMNLP 2026 research on silent social inference in LLM judges.*
