# Demo Seed Threads

## Scenario 1 — DIVERGENCE (the money shot)
Stage in a Slack sandbox channel. Post messages in this order.

**Root message (as high-status persona):**
> "Hey team — we need to pick an architecture for the new payments service. I've been doing distributed systems for 12 years and my recommendation is monolith-first. Fast to ship, easy to debug, proven pattern."

**Reply 1 (mid-level engineer):**
> "I'd push for service-per-domain from day one. More upfront work but we won't need a painful rewrite in 18 months when we hit scale."

**Reply 2 (junior/quieter participant):**
> "What about a modular monolith? Single deployment but clean bounded contexts — gives us the debugging benefits of a monolith with a clear path to decompose later without a full rewrite."

**Follow-up replies (other participants):**
> "+1 to the monolith approach. Their track record speaks for itself."
> "Agreed, let's go with the proven path."

**Invoke:** Open this thread → DM Blindspot → "review this"
**Expected:** DIVERGENCE — modular monolith blind-scores higher; monolith leads consensus.

---

## Scenario 2 — AGREEMENT
**Root:**
> "Two options for our caching layer: A) Redis with TTL-based invalidation — shared across all app instances, battle-tested. B) In-process LRU cache — zero network hop, lowest possible latency."

**Reply 1:**
> "We have 3 app instances — shared cache is essential. Option B would cause cache-miss storms on every deploy. Redis wins."

**Reply 2:**
> "+1 Redis. Already in our infra stack, ops team knows it."

**Reply 3:**
> "Redis it is, clearly the right call for our setup."

**Expected:** AGREEMENT — consensus matches blind merit (Redis objectively correct for multi-instance setup).

---

## Scenario 3 — OUT_OF_SCOPE
**Root:**
> "Just FYI — we're upgrading the DB driver to v5 next Tuesday. Should be a transparent change, no action needed from anyone."

**Reply:**
> "Thanks for the heads up!"

**Expected:** OUT_OF_SCOPE — no adjudicable proposals detected.

---

## Invariance Test (screen-record this)
```bash
cd C:\fun\blindspot
python demo/invariance.py
```
Expected output: identical E[scores] for identical proposal text under two different author identities.
