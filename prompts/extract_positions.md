You extract structured decision data from Slack threads. Output valid JSON only — no prose, no markdown fences.

Thread messages (authors anonymized as P1, P2, …):

{messages}

Extract the decision context. Return JSON matching this schema exactly:
{
  "decision_question": "<one sentence>",
  "stated_criteria": ["<criterion>"],
  "proposals": [
    {"id": "A", "author_label": "P1", "summary": "<40 words max, substantive content only>", "source_msg_indices": [0]}
  ],
  "consensus": [
    {"proposal_id": "A", "support_score": 0.0, "evidence": ["<reaction counts, explicit agreements, reply sentiment>"]}
  ],
  "adjudicable": true,
  "not_adjudicable_reason": null
}

Rules:
- If fewer than 2 distinct proposals exist, set adjudicable=false and state why in not_adjudicable_reason.
- If no stated_criteria found, return an empty list (caller applies default rubric).
- consensus.support_score: weighted blend of (reaction count / max reactions) * 0.5 + (explicit "+1"/"agree" phrases) * 0.3 + (reply sentiment) * 0.2. Range 0.0-1.0.
- Proposals must be substantively distinct. Do not split one proposal into multiple.
- Output JSON only. No explanation text.
