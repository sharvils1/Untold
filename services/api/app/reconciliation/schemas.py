import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.review.schemas import EvidenceOut

Kind = Literal["contradiction", "variation", "agreement", "unique"]
Action = Literal["accept", "edit", "keep_multiple", "reject", "defer"]
Ambiguity = Literal[
    "low_confidence", "inferred_only", "same_provider_only", "internal_difference",
    "incomplete_source",
]  # fmt: skip


class RunOut(BaseModel):
    id: uuid.UUID
    version: int
    algorithm_version: str
    source_count: int
    observation_count: int
    created_at: datetime


class SourceOut(BaseModel):
    extraction_id: uuid.UUID
    provider: str
    complete: bool


class ClaimOut(BaseModel):
    """One source's statement, read live from the discovery it came from. Owner-only."""

    discovery_id: uuid.UUID
    extraction_id: uuid.UUID
    provider: str
    label: str
    value: str
    basis: Literal["explicit", "mixed", "inferred"]
    confidence: float
    discovery_status: Literal["proposed", "confirmed", "edited", "rejected"]
    evidence: list[EvidenceOut]


class ProposedOut(BaseModel):
    discovery_id: uuid.UUID
    label: str
    value: str


class DecisionOut(BaseModel):
    id: int
    action: Action
    chosen_discovery_ids: list[uuid.UUID]
    label: str | None
    value: str | None
    decided_at: datetime


class NotMentionedOut(BaseModel):
    provider: str
    extraction_id: uuid.UUID


class GroupOut(BaseModel):
    id: uuid.UUID
    group_key: str
    kind: Kind
    category: str
    basis: Literal["explicit", "mixed", "inferred"]
    confidence: float | None
    independent_providers: int
    ambiguity: list[Ambiguity]
    reason: str
    proposed: ProposedOut | None
    claims: list[ClaimOut]
    not_mentioned_by: list[NotMentionedOut]
    decision: DecisionOut | None
    previous_decision_outdated: bool


class Summary(BaseModel):
    contradiction: int = 0
    variation: int = 0
    agreement: int = 0
    unique: int = 0
    decided: int = 0
    deferred: int = 0
    undecided: int = 0


class ReconciliationView(BaseModel):
    run: RunOut | None
    stale: bool
    eligible_observations: int
    sources: list[SourceOut]
    single_source: bool
    summary: Summary
    groups: list[GroupOut]


class RunResult(BaseModel):
    status: Literal["created", "unchanged"]
    run: RunOut


class DecisionIn(BaseModel):
    """The owner and the group come from the token and the path only."""

    model_config = ConfigDict(extra="forbid")
    run_id: uuid.UUID
    action: Action
    expected_decision_id: int | None = None
    chosen_discovery_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    label: str | None = Field(default=None, max_length=200)
    value: str | None = Field(default=None, max_length=1000)
