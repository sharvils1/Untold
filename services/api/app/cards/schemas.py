import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.identity.schemas import SourceOut

Freshness = Literal["current", "outdated"]
ClaimState = Literal["current", "changed", "removed"]


class CardOut(BaseModel):
    """A card as its owner sees it. Carries the claims' words, never evidence."""

    id: uuid.UUID
    lens: str
    version: int
    revision: int
    visibility: Literal["private"]
    origin: Literal["generated", "edited", "regenerated", "ai_proposed", "ai_edited"]
    identity_revision: int
    identity_hash: str
    snapshot_id: uuid.UUID | None
    variant: int
    content: dict[str, Any]
    content_hash: str
    provenance: dict[str, Any] | None = None
    freshness: Freshness
    claim_states: dict[str, ClaimState]
    created_at: datetime
    updated_at: datetime


class CardList(BaseModel):
    identity_revision: int
    eligible_count: int
    minimum: int
    limit: int
    cards: list[CardOut]


class GenerateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_identity_revision: int = Field(ge=0)


class GenerateOut(BaseModel):
    identity_revision: int
    created: list[CardOut]
    existing: int  # cards the user already had for the concepts found
    remaining: int  # concepts found that were not turned into cards this time


class ArtEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    palette: str | None = None
    motif: str | None = None
    composition: str | None = None


class EditIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    claim_ids: list[uuid.UUID] | None = Field(default=None, max_length=8)
    art: ArtEdit | None = None


class RegenerateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    expected_identity_revision: int = Field(ge=0)
    variant: int | None = Field(default=None, ge=0, le=10_000)
    replace_my_text: bool = False


class RegenerateOut(BaseModel):
    status: Literal["created", "unchanged"]
    card: CardOut
    dropped: list[uuid.UUID]
    ai_text_replaced: bool = False  # model-written text was re-made by the engine


class RevisionSummary(BaseModel):
    revision: int
    origin: str
    identity_revision: int
    identity_hash: str
    snapshot_id: uuid.UUID | None
    variant: int
    content_hash: str
    provenance: dict[str, Any] | None = None
    title: str
    created_at: datetime


class RevisionOut(RevisionSummary):
    content: dict[str, Any]


class ClaimProvenance(BaseModel):
    attribute_id: uuid.UUID
    state: ClaimState
    support: str | None
    sources: list[SourceOut]


class Provenance(BaseModel):
    claims: list[ClaimProvenance]


class DeleteOut(BaseModel):
    deleted: bool
    revisions_deleted: int
