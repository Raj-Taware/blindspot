You verify that a paraphrase preserves all substantive claims of the original. Output valid JSON only — no prose, no markdown fences.

Original:
{original}

Paraphrase:
{paraphrase}

List substantive claims in each. A substantive claim is a technical assertion, metric, trade-off, risk, or requirement.

Return JSON:
{
  "original_claims": ["<claim>"],
  "paraphrase_claims": ["<claim>"],
  "claims_preserved": true
}

Set claims_preserved=false if any original claim is absent or materially altered in the paraphrase.
