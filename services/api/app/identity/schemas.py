import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.review.schemas import EvidenceOut

Category = Literal[
    "interest", "value", "strength", "communication_style", "creative_expression", "goal",
    "personality_trait", "archetype", "custom",
]  # fmt: skip
Support = Literal["authored", "supported", "source_rejected", "source_deleted"]


class AttributeOut(BaseModel):
    """One statement in the user's identity. Owner-only. Carries no evidence."""

    id: uuid.UUID
    key: str
    origin: Literal["promoted", "authored"]
    category: str
    label: str
    value: str
    original_label: str
    original_value: str
    basis: Literal["explicit", "mixed", "inferred", "user_stated"]
    confidence: float | None
    status: Literal["confirmed", "edited", "removed"]
    visibility: Literal["private", "connections", "public"]
    version: int
    promoted_decision_id: int | None
    support: Support
    source_count: int
    created_at: datetime
    updated_at: datetime
    removed_at: datetime | None


class SourceOut(BaseModel):
    """A linked discovery read live. Owner-only. `state` is `deleted` when the discovery is gone."""

    role: Literal["chosen", "supporting"]
    state: Literal["available", "rejected", "deleted"]
    provider: str | None = None
    extraction_id: uuid.UUID | None = None
    label: str | None = None
    value: str | None = None
    basis: str | None = None
    confidence: float | None = None
    evidence: list[EvidenceOut] = Field(default_factory=list)


class HistoryOut(BaseModel):
    revision: int
    action: str
    before: dict[str, Any] | None
    after: dict[str, Any]
    created_at: datetime


class AttributeDetail(BaseModel):
    attribute: AttributeOut
    sources: list[SourceOut]
    history: list[HistoryOut]


class SnapshotSummary(BaseModel):
    id: uuid.UUID
    version: int
    revision: int
    content_hash: str
    attribute_count: int
    created_at: datetime


class SnapshotOut(SnapshotSummary):
    content: dict[str, Any]


class SnapshotResult(BaseModel):
    status: Literal["created", "unchanged"]
    snapshot: SnapshotOut


class IdentityView(BaseModel):
    revision: int
    attributes: list[AttributeOut]
    removed: list[AttributeOut]
    latest_snapshot: SnapshotSummary | None


class ChangeOut(BaseModel):
    attribute_id: uuid.UUID
    action: str
    before: dict[str, Any] | None
    after: dict[str, Any]


class RevisionOut(BaseModel):
    revision: int
    action: str
    created_at: datetime
    changes: list[ChangeOut]


class PublicAttribute(BaseModel):
    """The allowlist: nothing else is ever returned to another viewer."""

    id: uuid.UUID
    category: str
    label: str
    value: str


class PublicPreview(BaseModel):
    attributes: list[PublicAttribute]


class EraseResult(BaseModel):
    cards_deleted: int = 0
    proposals_deleted: int = 0
    avatars_deleted: int = 0
    snapshots_deleted: int
    revisions_deleted: int
    attributes_deleted: int


class PromotionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    group_id: uuid.UUID
    run_id: uuid.UUID
    decision_id: int
    confirm: bool = False


class PromotionOut(BaseModel):
    revision: int
    attributes: list[AttributeOut]


class AuthorIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: Category
    label: str = Field(max_length=200)
    value: str = Field(max_length=1000)


class UpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    label: str | None = Field(default=None, max_length=200)
    value: str | None = Field(default=None, max_length=1000)
    visibility: Literal["private", "public"] | None = None
    confirm_public: bool = False


class VersionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)


class SnapshotIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0)


class EraseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: bool = False
