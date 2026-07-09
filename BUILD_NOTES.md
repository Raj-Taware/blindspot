# BUILD_NOTES

## Slack API — verified from docs.slack.dev (2026-07-09)

- `assistant.search.context`: confirmed. Has `disable_semantic_search` (bool) for keyword-only fallback. Scopes: `search:read.files`, `search:read.public`, `search:read.users`. Keyword fallback built — do not assume semantic search available in sandbox.
- `app_context_changed`: confirmed. Payload: `event["context"]["entities"]` — list of `{type, value, team_id}`. Type `"slack#/types/channel_id"` → channel_id; `"slack#/types/message_ts"` → thread_ts. Requires scope `assistant:write` + `agent_view` feature in app manifest.
- `assistant.threads.setStatus`: confirmed. Primary scope: `chat:write`. Params: `channel_id`, `thread_ts`, `status`, `loading_messages`.

## Decisions

- **Kendall tau**: hand-rolled in `divergence.py`. Sign convention: +1 = identical ranking, -1 = reversed. Bug found and fixed during test: subtraction was inverted (concordant pairs counted as discordant). Fix: swap `rank_b[ranking_a[i]] - rank_b[ranking_a[j]]` → `rank_b[ranking_a[j]] - rank_b[ranking_a[i]]`.
- **Contamination uses JUDGE_MODEL** (not FAST_MODEL): pattern recognition in noisy social text benefits from stronger reasoning.
- **Author anonymization in ingest.py only**: real user IDs never propagate beyond `author_map` dict, used only for final DM addressing.
- **Default criteria**: `["feasibility", "risk", "cost/effort", "alignment with stated goal"]`. Disclosed in report when applied.
- **Divergence thresholds**: AGREEMENT ≥ 0.7 Kendall τ, DIVERGENCE < 0.7. Tunable.
- **M1 build order**: full pipeline tested offline against fixtures before any Slack wiring. 28/28 tests pass.

## Cut features (if behind schedule)

- M4 MCP connector path: timebox 0.5 day. Fall back to direct Web API if Anthropic connector auth is painful.
- App Home tab: not implemented.
- Pairwise-comparison judge mode: rubric mode (default) implemented; pairwise is stretch.
