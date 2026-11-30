import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from app.profiles.interests import INTEREST_IDS, MAX_INTERESTS

# Mirrors the database rules (is_valid_display_name / is_valid_introduction): the API rejects first
# with a readable error, the database stays the last line of defence.
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_SPOOFING = re.compile("[\u00a0\u1680\u2000-\u200f\u2028-\u202f\u205f-\u206f\u3000\ufeff]")


def _clean_line(v: str, label: str, max_len: int) -> str:
    v = v.strip()
    if not v:
        raise ValueError(f"{label} must not be empty")
    if len(v) > max_len:
        raise ValueError(f"{label} must be at most {max_len} characters")
    if _CONTROL.search(v) or _SPOOFING.search(v):
        raise ValueError(f"{label} contains characters that are not allowed")
    return v


class ProfileOut(BaseModel):
    """The caller's own profile. Owner-only data: this schema is never used for other users."""

    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    display_name: str | None
    introduction: str | None
    interests: list[str]
    onboarded_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ProfileUpdate(BaseModel):
    """Onboarding save. Unknown fields (including any `user_id`) are rejected with 422: the owner
    is always the verified token's subject."""

    model_config = ConfigDict(extra="forbid")

    display_name: str
    introduction: str | None = None
    interests: list[str] = []

    @field_validator("display_name")
    @classmethod
    def _name(cls, v: str) -> str:
        return _clean_line(v, "Display name", 40)

    @field_validator("introduction")
    @classmethod
    def _intro(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return _clean_line(v, "Introduction", 280)

    @field_validator("interests")
    @classmethod
    def _interests(cls, v: list[str]) -> list[str]:
        if len(v) > MAX_INTERESTS:
            raise ValueError(f"Choose at most {MAX_INTERESTS} interests")
        if len(set(v)) != len(v):
            raise ValueError("Interests must not repeat")
        if any(i not in INTEREST_IDS for i in v):
            raise ValueError("Unknown interest")
        return v


class InterestOut(BaseModel):
    id: str
    label: str
