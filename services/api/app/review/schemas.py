import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class EvidenceOut(BaseModel):
    provider: str
    kind: Literal["quote", "observation", "inference"]
    text: str


class DiscoverySource(BaseModel):
    provider: str
    extraction_id: uuid.UUID
    chunk_index: int
    chunk_total: int
    imported_at: datetime


class DiscoveryOut(BaseModel):
    """One AI-proposed attribute with its provenance. Owner-only: never use for other users."""

    id: uuid.UUID
    attr_id: str
    category: str
    label: str
    value: str
    original_label: str
    original_value: str
    basis: Literal["explicit", "mixed", "inferred"]
    confidence: float
    status: Literal["proposed", "confirmed", "edited", "rejected"]
    visibility: Literal["private", "connections", "public"]
    evidence: list[EvidenceOut]
    source: DiscoverySource
    conflict: bool


class DecisionIn(BaseModel):
    """A user decision. The owner and the discovery come from the token and the path only."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["confirm", "reject", "edit"]
    label: str | None = None
    value: str | None = None
