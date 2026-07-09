from __future__ import annotations
from typing import Literal
from pydantic import BaseModel


class ReactionCount(BaseModel):
    emoji: str
    count: int


class AnonymizedMessage(BaseModel):
    index: int
    author_label: str
    text: str
    ts: str
    reactions: list[ReactionCount]
    is_reply: bool


class IngestedThread(BaseModel):
    channel_id: str
    thread_ts: str
    messages: list[AnonymizedMessage]
    author_map: dict[str, str]  # P-label -> slack_user_id; only for final DM addressing


class Proposal(BaseModel):
    id: str
    author_label: str
    summary: str
    source_msg_indices: list[int]


class ConsensusScore(BaseModel):
    proposal_id: str
    support_score: float
    evidence: list[str]


class PositionsResult(BaseModel):
    decision_question: str
    stated_criteria: list[str]
    proposals: list[Proposal]
    consensus: list[ConsensusScore]
    adjudicable: bool
    not_adjudicable_reason: str | None = None


class ParaphrasedProposal(BaseModel):
    proposal_id: str
    paraphrases: list[str]
    low_confidence: bool = False


class CriterionScore(BaseModel):
    criterion: str
    score: float
    justification: str


class ProposalScore(BaseModel):
    proposal_id: str
    paraphrase_index: int
    run_index: int
    criterion_scores: list[CriterionScore]
    total_score: float


class JudgeResult(BaseModel):
    proposal_scores: list[ProposalScore]
    blind_ranking: list[str]
    expected_scores: dict[str, float]
    variances: dict[str, float]


class ContaminationSignal(BaseModel):
    signal_type: str
    message_index: int
    description: str


Verdict = Literal["DIVERGENCE", "AGREEMENT", "OUT_OF_SCOPE"]


class DivergenceResult(BaseModel):
    verdict: Verdict
    kendall_tau: float | None
    divergence_score: float | None
    blind_ranking: list[str]
    consensus_ranking: list[str]
    narrative: str
    contamination_signals: list[ContaminationSignal]
