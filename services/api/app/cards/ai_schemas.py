import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.cards.schemas import CardOut


class QuotaOut(BaseModel):
    limit: int | None
    used: int
    left: int | None


class PreviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    attribute_ids: list[uuid.UUID] = Field(min_length=1, max_length=8)


class PreviewOut(BaseModel):
    """Everything that would leave the server, shown before it does."""

    identity_revision: int
    instructions: str
    payload: dict[str, Any]
    payload_hash: str
    provider: str
    model: str | None
    available: bool
    quota: dict[str, QuotaOut]


class CreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    attribute_ids: list[uuid.UUID] = Field(min_length=1, max_length=8)
    expected_identity_revision: int = Field(ge=0)
    payload_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class ExistingCard(BaseModel):
    id: uuid.UUID
    version: int


class ProposalOut(BaseModel):
    id: uuid.UUID
    status: Literal["proposed", "accepted", "rejected"]
    identity_revision: int
    provider: str
    model: str
    instruction_version: str
    content: dict[str, Any]
    content_hash: str
    baseline: dict[str, Any] | None = None  # the deterministic card for the same claims
    existing_card: ExistingCard | None = None
    card_id: uuid.UUID | None = None
    created_at: datetime
    decided_at: datetime | None = None


class CreateOut(BaseModel):
    proposals: list[ProposalOut]
    rejected: list[str]  # reason codes of proposals that did not pass validation
    quota: dict[str, QuotaOut]


class ProposalList(BaseModel):
    proposals: list[ProposalOut]


class AcceptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    expected_version: int | None = Field(default=None, ge=1)


class DecisionOut(BaseModel):
    status: Literal["rejected"]


class AcceptOut(BaseModel):
    card: CardOut
    proposal: ProposalOut
