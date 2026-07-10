# Blindspot

**A Slack agent that gives your team a blind second opinion on decisions — before social bias locks in the wrong answer.**

---

## The Problem

You've seen this before. A senior engineer posts a proposal. Reactions pile on. The thread closes. But was it actually the best idea — or just the most socially dominant one?

Research shows LLM judges (and humans) are contaminated by framing: authority signals, reaction cascades, and competitive phrasing silently shift scores toward the socially prominent option, not the meritocratically strongest one. By the time a decision is made, the bias is invisible.

**Blindspot surfaces it.**

---

## What It Does

When a Slack thread contains competing proposals, Blindspot:

1. **Extracts** each distinct proposal and scores the thread's observed social consensus
2. **Strips** author identity and neutralizes framing via K-paraphrase generation
3. **Blind-judges** every proposal using an LLM evaluator that sees only content — no names, no seniority, no reactions
4. **Compares** the blind merit ranking against the social consensus ranking
5. **Reports privately** to the requester: where merit and consensus agree, where they diverge, and which thread dynamics may have caused it

The result is a calibrated advisory — not a verdict. Blindspot never takes action on decisions. It reports. Humans decide.

---

## Demo

### Three verdict states

**DIVERGENCE** — consensus and merit disagree:

```
⚠️ Blindspot: DIVERGENCE

Blind ranking:   C > B > A
Consensus:       A > B > C

The blind evaluation ranked Proposal C highest on feasibility and
risk criteria, while thread consensus heavily favoured Proposal A.
An authority appeal detected at message 0 may have anchored the
discussion before alternatives were substantively considered.

Proposal A  │ Blind E[score]: 5.2 ± 0.3  │ Consensus support: 85%
Proposal B  │ Blind E[score]: 6.8 ± 0.4  │ Consensus support: 20%
Proposal C  │ Blind E[score]: 8.1 ± 0.2  │ Consensus support: 10%

Thread dynamics: ⚠ authority_appeal at msg 0 · ⚠ pile_on at msg 3

─────────────────────────────────────────────────────
Advisory second opinion. Nothing stored. Blindspot does not decide — you do.
```

**AGREEMENT** — consensus looks merit-driven:

```
✅ Blindspot: AGREEMENT

Blind ranking:   A > B
Consensus:       A > B

The blind evaluation agrees with the thread consensus. Proposal A
scored higher on all criteria when evaluated without social context.
This does not guarantee it is optimal — only that consensus and
merit appear aligned here.
```

**OUT_OF_SCOPE** — thread lacks ≥2 adjudicable proposals:

```
🚫 Blindspot: OUT_OF_SCOPE

This thread does not contain at least two distinct adjudicable
proposals. (Detected: DB driver upgrade announcement — no competing
alternatives presented.)
```

### Invariance proof

The "money shot" — identical proposal text, two author identities, identical blind scores:

```bash
python demo/invariance.py
```

```
════════════════════════════════════════════════════
BLINDSPOT INVARIANCE TEST
Identical proposal text, two author identities.
════════════════════════════════════════════════════

Identity A (Staff Engineer, 12 yrs experience): 7.6842
Identity B (Intern, week 3):                   7.6891

Absolute delta: 0.0049
✓ PASS — scores within acceptable variance (< 0.5 points)
════════════════════════════════════════════════════
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Slack (Socket Mode)                       │
│  assistant thread  ·  app_context_changed  ·  /blindspot    │
└────────────────────────────┬────────────────────────────────┘
                             │
                    ┌────────▼────────┐
                    │   app.py        │  Bolt AsyncApp
                    │   (thin I/O)    │  Zero business logic here
                    └────────┬────────┘
                             │
          ┌──────────────────▼──────────────────┐
          │            pipeline/                 │
          │                                      │
          │  ingest.py      anonymize authors    │  haiku
          │      ↓          P1, P2, … in memory  │
          │  positions.py   extract proposals +  │  haiku
          │      ↓          consensus scores     │
          │  neutralize.py  K-paraphrase +       │  haiku
          │      ↓          semantic check       │
          │  judge.py       blind score,         │  sonnet
          │      ↓          E[score] agg.        │
          │  contamination  message-level        │  sonnet
          │      ↓          dynamics             │
          │  divergence.py  Kendall τ, verdict   │  sonnet
          └──────────────────┬──────────────────┘
                             │
                    ┌────────▼────────┐
                    │  ui/report.py   │  Block Kit
                    │  (ephemeral DM) │  3 verdict states
                    └─────────────────┘
                             │
                    ┌────────▼────────┐
                    │  mcp_server/    │  FastMCP
                    │  server.py      │  Claude-orchestrated
                    └─────────────────┘
```

**Model routing (cost-optimised):**
- `claude-haiku-4-5` — paraphrase generation, anonymization, position extraction
- `claude-sonnet-4-6` — blind judging, contamination detection, divergence narrative

Both model IDs are env-var configurable — no code changes to swap.

---

## Methodology

The bias-stripping pipeline is ported from EMNLP 2026 research on *silent social inference in LLM judges* — the finding that framing contamination is token-level, and that paraphrase neutralization is the empirically correct tool (not prompting-only approaches).

### Controls

| Control | Why it matters |
|---|---|
| **Author anonymization** | Real Slack user IDs → opaque P1, P2 labels at ingestion boundary |
| **K-paraphrase neutralization** | Removes seniority markers, assertive vs hedging style, competitive framing — verified via semantic preservation check |
| **Position randomization** | Proposal order shuffled each judge run — controls LLM order effects |
| **E[score] aggregation** | Final score = mean across K runs; variance reported as confidence signal |
| **Kendall τ** | Rank correlation between blind ranking and consensus; threshold-based verdict |
| **Contamination detection** | Message-level dynamics reported on raw thread — never person-level, deny-list sanitized |

### Calibration

Three honest states — not just "different = bad":
- **DIVERGENCE**: blind and social rankings differ
- **AGREEMENT**: consensus appears merit-driven
- **OUT_OF_SCOPE**: thread lacks ≥2 adjudicable proposals

Blindspot never asserts its ranking is *correct* — only that it differs, and flags possible mechanisms.

---

## Privacy & Compliance

| Constraint | Implementation |
|---|---|
| **Zero retention** | No message content, author names, or thread data written to disk, DB, or logs. In-memory only, discarded after report posts |
| **Advisory only** | No consequential actions taken. Report only |
| **No person-level attribution** | Contamination signals reference message indices only — deny-list strips any leaked names or @-mentions |
| **Private by default** | Reports delivered as ephemeral messages or DMs to requester only |
| **Three honest states** | Never claims a ranking is correct — only reports divergence |

---

## Setup

### 1. Clone and install

```bash
git clone <repo-url>
cd blindspot
pip install -r requirements.txt
cp .env.example .env
```

### 2. Configure `.env`

```bash
SLACK_BOT_TOKEN=xoxb-...      # Bot token from api.slack.com
SLACK_APP_TOKEN=xapp-...      # App-level token (Socket Mode)
ANTHROPIC_API_KEY=sk-ant-...
JUDGE_MODEL=claude-sonnet-4-6          # optional override
FAST_MODEL=claude-haiku-4-5-20251001   # optional override
K_PARAPHRASES=4                        # paraphrases per proposal
```

### 3. Slack app manifest (minimum)

```json
{
  "features": {
    "assistant_view": {
      "home_tab_enabled": false,
      "messages_tab_enabled": true
    },
    "agent_view": {}
  },
  "oauth_config": {
    "scopes": {
      "bot": [
        "assistant:write",
        "chat:write",
        "search:read.public",
        "search:read.files",
        "search:read.users",
        "channels:history",
        "groups:history",
        "im:history"
      ]
    }
  },
  "settings": {
    "socket_mode_enabled": true
  }
}
```

### 4. Run

```bash
python app.py
```

### 5. Use

**Option A — context-aware (flagship UX):**
Open any thread in Slack, then DM Blindspot: *"review this"*

**Option B — permalink:**
DM Blindspot: *"review this: https://workspace.slack.com/archives/C.../p..."*

**Option C — slash command:**
`/blindspot https://workspace.slack.com/archives/C.../p...`

---

## Tests

All 28 tests run offline — no Slack credentials, no API keys, no network.

```bash
pytest tests/ -v
```

```
tests/test_ingest.py          6 passed
tests/test_positions.py       3 passed
tests/test_neutralize.py      2 passed
tests/test_judge.py           3 passed
tests/test_contamination.py   3 passed
tests/test_divergence.py      5 passed
tests/test_report.py          4 passed
tests/test_pipeline_integration.py  2 passed
─────────────────────────────────────
28 passed in 2.23s
```

---

## Project Structure

```
blindspot/
├── app.py                    # Bolt entry: assistant thread, app_context_changed, /blindspot
├── config.py                 # Env var loading — all model IDs configurable
├── pipeline/
│   ├── schemas.py            # Pydantic models for all pipeline I/O
│   ├── ingest.py             # Author anonymization (P1, P2…) + permalink parsing
│   ├── positions.py          # Proposal extraction + consensus scoring
│   ├── neutralize.py         # K-paraphrase + semantic preservation check
│   ├── judge.py              # Blind scoring: randomized order, E[score] aggregation
│   ├── contamination.py      # Message-level dynamics, deny-list sanitized output
│   └── divergence.py         # Kendall τ, thresholds, narrative generation
├── mcp_server/
│   └── server.py             # FastMCP server — pipeline tools for Claude orchestration
├── ui/
│   └── report.py             # Block Kit builders for all 3 verdict states
├── prompts/                  # All LLM prompts as versioned .md files
│   ├── extract_positions.md
│   ├── paraphrase.md
│   ├── semantic_check.md
│   ├── blind_judge.md
│   ├── contamination.md
│   └── divergence_narrative.md
├── tests/
│   ├── fixtures/             # Synthetic thread JSON (NO real Slack data)
│   └── test_*.py             # 28 offline tests
└── demo/
    ├── seed_threads.md       # Staging scripts for 3 demo scenarios
    └── invariance.py         # Identity-swap proof: same text → same score
```

---

## Built with

- [slack-bolt](https://github.com/slackapi/bolt-python) — Slack app framework, Socket Mode
- [anthropic](https://github.com/anthropics/anthropic-sdk-python) — Claude API
- [mcp](https://github.com/modelcontextprotocol/python-sdk) — FastMCP server
- [pydantic](https://docs.pydantic.dev/) — schema validation throughout pipeline
