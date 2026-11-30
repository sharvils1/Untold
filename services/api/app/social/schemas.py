"""Request and response shapes for the social graph and Circles (spec 10).

Response models are the allowlist: FastAPI drops every field not declared here, so a field added to
a database function later is not exposed by accident.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Person(BaseModel):
    handle: str
    display_name: str | None = None
    has_avatar: bool = False


class SharedAttribute(BaseModel):
    category: str
    label: str


class SharedInterest(BaseModel):
    id: str
    label: str


class ConnectionState(BaseModel):
    state: Literal["none", "pending_out", "pending_in", "connected", "declined"]
    id: uuid.UUID | None = None


class DiscoverCardClaim(BaseModel):
    category: str
    label: str
    value: str
    kind: str


class DiscoverCardArt(BaseModel):
    palette: str
    motif: str
    composition: str
    seed: str


class DiscoverCard(BaseModel):
    id: str
    lens: str
    title: str
    description: str
    claims: list[DiscoverCardClaim]
    art: DiscoverCardArt


class DiscoverItem(Person):
    introduction: str | None = None
    cards: list[DiscoverCard]
    shared_attributes: list[SharedAttribute]
    shared_interests: list[SharedInterest]
    reasons: list[str]
    shared_count: int
    following: bool
    connection: ConnectionState


class Related(BaseModel):
    id: uuid.UUID | None = None
    since: datetime
    person: Person | None = None  # null only for a blocked person who took their page down


class FollowState(BaseModel):
    following: bool


class ConnectionResult(BaseModel):
    state: Literal["none", "pending_out", "connected", "declined"]
    id: uuid.UUID | None = None


class BlockResult(BaseModel):
    blocked: bool
    id: uuid.UUID | None = None


class HandleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    handle: str = Field(max_length=64)


class Notice(BaseModel):
    id: uuid.UUID
    kind: str
    created_at: datetime
    read: bool
    actor: Person
    circle: "CircleRef | None" = None


class CircleRef(BaseModel):
    id: uuid.UUID
    name: str


class Notices(BaseModel):
    unread: int
    items: list[Notice]


class ReadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[uuid.UUID] | None = Field(default=None, max_length=100)


class CircleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=80)
    description: str | None = Field(default=None, max_length=400)
    visibility: Literal["public", "private"]


class CircleCard(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    created_at: datetime
    member_count: int
    my_role: Literal["owner", "moderator", "member"] | None = None


class MyCircle(BaseModel):
    id: uuid.UUID
    name: str
    visibility: Literal["public", "private"]
    my_role: Literal["owner", "moderator", "member"]
    member_count: int


class MyCircles(BaseModel):
    member: list[MyCircle]
    requested: list[CircleRef]


class CircleMember(BaseModel):
    member_id: uuid.UUID | None = None  # only for owners and moderators
    role: Literal["owner", "moderator", "member"]
    joined_at: datetime
    person: Person | None = None  # null: someone who took their page down


class CircleRequest(BaseModel):
    id: uuid.UUID
    since: datetime
    person: Person


class CircleDetail(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    visibility: Literal["public", "private"]
    created_at: datetime
    member_count: int | None = None
    my_role: Literal["owner", "moderator", "member"] | None = None
    my_state: Literal["none", "requested", "member"]
    members: list[CircleMember] | None = None
    requests: list[CircleRequest] | None = None


class CircleJoin(BaseModel):
    state: Literal["member", "requested", "none"]


class RoleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["moderator", "member"]


Notice.model_rebuild()
