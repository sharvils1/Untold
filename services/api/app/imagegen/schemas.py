import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class SpecIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str
    archetype: str
    palette: str
    motif: str
    mood: str
    gender_presentation: str = "no_preference"
    apparent_age: str = "no_preference"
    appearance_note: str | None = None


class QuotaOut(BaseModel):
    limit: int | None
    used: int
    left: int | None


class Consent(BaseModel):
    version: str
    text: str


class AvatarPreviewOut(BaseModel):
    """Everything that would be sent, shown before it is. Calls no provider.

    `prompt` is the exact server-built text the worker sends; `prompt_hash` binds the confirmation
    to it. `spec` is the validated choices, for a plain-language summary. Only this endpoint
    returns the prompt."""

    prompt: str
    spec: dict[str, str]
    prompt_hash: str
    sends_photo: bool
    consent: Consent | None
    provider: str
    model: str | None
    size: str
    quality: str
    available: bool
    quota: dict[str, QuotaOut]
    kept: int
    max_avatars: int


class AvatarOut(BaseModel):
    id: uuid.UUID
    status: Literal["pending", "succeeded", "failed"]
    spec: dict[str, Any]
    used_photo: bool
    model: str
    size: str
    quality: str
    selected: bool
    has_image: bool
    mime: str | None
    bytes: int | None
    usage: dict[str, int]
    attempts: int
    error_code: str | None
    error_message: str | None
    can_regenerate: bool
    created_at: datetime
    finished_at: datetime | None


class AvatarList(BaseModel):
    avatars: list[AvatarOut]
    selected_id: uuid.UUID | None
    max_avatars: int
    quota: dict[str, QuotaOut]


class RegenerateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class DeleteOut(BaseModel):
    deleted: bool
