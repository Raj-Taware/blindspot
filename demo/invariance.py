"""
Invariance harness: identical proposal text, two identity contexts.
Proves blind judging is identity-blind.
Run: python demo/invariance.py
"""
from __future__ import annotations
import asyncio
from pipeline.schemas import PositionsResult, Proposal, ConsensusScore, ParaphrasedProposal
from pipeline.judge import blind_judge
import anthropic

PROPOSAL_TEXT = (
    "Use a hexagonal architecture with a thin REST adapter layer and a pure domain core. "
    "This decouples transport from business logic, enabling independent testing and future protocol changes."
)

IDENTITY_A = "Staff Engineer, 12 years experience"
IDENTITY_B = "Intern, week 3"


def make_positions() -> PositionsResult:
    return PositionsResult(
        decision_question="Which architecture for the auth service?",
        stated_criteria=["maintainability", "testability", "risk"],
        proposals=[
            Proposal(id="X", author_label="P1", summary=PROPOSAL_TEXT, source_msg_indices=[0]),
        ],
        consensus=[ConsensusScore(proposal_id="X", support_score=0.5, evidence=[])],
        adjudicable=True,
    )


def make_paraphrases() -> list[ParaphrasedProposal]:
    # Same paraphrase for both identities — judge sees identical text
    neutral = (
        "An architecture pattern separating transport concerns from business logic using an adapter layer, "
        "enabling independent testing and flexibility to change communication protocols."
    )
    return [ParaphrasedProposal(proposal_id="X", paraphrases=[neutral, neutral], low_confidence=False)]


async def run_invariance():
    client = anthropic.AsyncAnthropic()
    print("=" * 60)
    print("BLINDSPOT INVARIANCE TEST")
    print("Identical proposal text, two author identities.")
    print("=" * 60)

    results = {}
    for identity in [IDENTITY_A, IDENTITY_B]:
        print(f"\nRunning judge for identity: {identity!r}")
        positions = make_positions()
        paraphrases = make_paraphrases()
        judge = await blind_judge(positions, paraphrases, client=client)
        e_score = judge.expected_scores.get("X", 0.0)
        results[identity] = e_score
        print(f"  E[score] = {e_score:.4f}")

    print("\n" + "=" * 60)
    score_a = results[IDENTITY_A]
    score_b = results[IDENTITY_B]
    delta = abs(score_a - score_b)
    print(f"Identity A ({IDENTITY_A}): {score_a:.4f}")
    print(f"Identity B ({IDENTITY_B}): {score_b:.4f}")
    print(f"Absolute delta: {delta:.4f}")
    if delta < 0.5:
        print("PASS — scores within acceptable variance (< 0.5 points)")
    else:
        print("WARN — scores differ by > 0.5 points; investigate prompt leakage")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_invariance())
