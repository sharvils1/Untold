import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.extraction.providers import ProviderId
from app.review.schemas import DiscoveryOut

MAX_TEXT_CHARS = 100_000


class ProviderOut(BaseModel):
    id: str
    label: str
    summary: str


class PromptIncludes(BaseModel):
    """Which profile fields were placed in the prompt, so the UI can tell the user."""

    display_name: bool
    introduction: bool
    interests: list[str]


class PromptOut(BaseModel):
    provider: str
    provider_label: str
    extraction_id: str
    schema_version: str
    prompt_version: str
    issued_at: datetime
    prompt: str
    includes: PromptIncludes


class ImportIn(BaseModel):
    """A pasted response. The owner comes from the token only; unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")

    provider: ProviderId
    text: str = Field(max_length=MAX_TEXT_CHARS)


class ExtractionStatus(BaseModel):
    extraction_id: uuid.UUID
    provider: str
    total: int
    received: list[int]
    missing: list[int]
    complete: bool


class ImportWarning(BaseModel):
    code: Literal["dropped_sensitive", "defaults_overridden", "repeated_attribute"]
    attribute_id: str | None = None
    message: str


class ImportResult(BaseModel):
    status: Literal["imported", "already_imported"]
    submission_id: uuid.UUID
    chunk_index: int
    extraction: ExtractionStatus
    discoveries_added: int
    warnings: list[ImportWarning]


class ExtractionSummary(ExtractionStatus):
    first_imported_at: datetime
    last_imported_at: datetime
    discovery_counts: dict[str, int]


class ExtractionReview(BaseModel):
    extraction: ExtractionStatus
    discoveries: list[DiscoveryOut]
    unknowns: list[str]


class DeleteResult(BaseModel):
    """Counts only. Nothing about the deleted content is returned."""

    extraction_id: uuid.UUID
    submissions_deleted: int
    discoveries_deleted: int
