"""Request and response shapes for public profiles (spec 09)."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.privacy.public_profile import MAX_CARDS


class HandleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    handle: str = Field(max_length=64)


class ChoicesIn(BaseModel):
    """What the owner wants on the page. Everything defaults to off."""

    model_config = ConfigDict(extra="forbid")
    show_display_name: bool = False
    show_introduction: bool = False
    show_interests: bool = False
    card_ids: list[uuid.UUID] = Field(default_factory=list, max_length=MAX_CARDS)
    avatar_id: uuid.UUID | None = None

    @field_validator("card_ids")
    @classmethod
    def _distinct(cls, v: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(set(v)) != len(v):
            raise ValueError("A card can be chosen once")
        return v

    def cfg(self) -> dict[str, Any]:
        return {
            "show_display_name": self.show_display_name,
            "show_introduction": self.show_introduction,
            "show_interests": self.show_interests,
            "avatar_id": None if self.avatar_id is None else str(self.avatar_id),
            "card_ids": [str(i) for i in self.card_ids],
        }


class PublishIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    choices: ChoicesIn
    preview_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirm: bool = False


class BlockedCard(BaseModel):
    id: uuid.UUID
    reason: str  # not_public | not_found
    blocked_labels: list[str]  # the owner's own statements that keep it off the page


class PreviewOut(BaseModel):
    """What a visitor would receive, for the choices sent. Owner-only."""

    handle: str | None
    body: dict[str, Any]
    preview_hash: str
    empty: bool
    can_publish: bool
    blocked_cards: list[BlockedCard]
    avatar_unavailable: bool
    notes: list[str]
    withheld: dict[str, int]  # how many of the owner's own items stay private


class CandidateCard(BaseModel):
    id: uuid.UUID
    lens: str
    title: str
    publishable: bool
    blocked_labels: list[str]


class CandidateAvatar(BaseModel):
    id: uuid.UUID
    created_at: datetime
    used_photo: bool
    selected: bool


class StateOut(BaseModel):
    handle: str | None
    published: bool
    published_at: datetime | None
    revision: int | None
    url_path: str | None
    choices: ChoicesIn
    cards: list[CandidateCard]
    avatars: list[CandidateAvatar]
    max_cards: int = MAX_CARDS
    display_name: str | None
    has_introduction: bool
    interest_count: int
