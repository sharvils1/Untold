"""Routes for the social graph and Circles (spec 10). Thin: parse, call the service, return."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.social import schemas, service

router = APIRouter(prefix="/api", tags=["social"])
CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]
Handle = Annotated[str, Path(max_length=64)]
Kind = Literal["following", "followers", "connections", "requests_in", "requests_out", "blocked"]
Limit = Annotated[int, Query(ge=1, le=30)]
Offset = Annotated[int, Query(ge=0, le=1000)]


@router.get("/discover", response_model=list[schemas.DiscoverItem])
def discover(user: CurrentUser, database: Db, limit: Limit = 20, offset: Offset = 0):
    return service.discover(database, user, limit, offset)


@router.get("/people/{kind}", response_model=list[schemas.Related])
def people(
    kind: Literal[
        "following", "followers", "connections", "requests_in", "requests_out", "blocked"
    ],
    user: CurrentUser,
    database: Db,
):
    return service.people(database, user, kind)


@router.post("/follows/{handle}", response_model=schemas.FollowState)
def follow(handle: Handle, user: CurrentUser, database: Db):
    return service.follow(database, user, handle)


@router.delete("/follows/{handle}", response_model=schemas.FollowState)
def unfollow(handle: Handle, user: CurrentUser, database: Db):
    return service.unfollow(database, user, handle)


@router.post("/connections", response_model=schemas.ConnectionResult)
def connect(body: schemas.HandleIn, user: CurrentUser, database: Db):
    return service.connect(database, user, body.handle)


@router.post("/connections/{connection_id}/accept", response_model=schemas.ConnectionResult)
def accept(connection_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.respond(database, user, connection_id, True)


@router.post("/connections/{connection_id}/decline", response_model=schemas.ConnectionResult)
def decline(connection_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.respond(database, user, connection_id, False)


@router.delete("/connections/{connection_id}", response_model=schemas.ConnectionResult)
def end_connection(connection_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.end_connection(database, user, connection_id)


@router.post("/blocks", response_model=schemas.BlockResult)
def block(body: schemas.HandleIn, user: CurrentUser, database: Db):
    return service.block(database, user, body.handle)


@router.delete("/blocks/{block_id}", response_model=schemas.BlockResult)
def unblock(block_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.unblock(database, user, block_id)


@router.get("/notifications", response_model=schemas.Notices)
def notifications(user: CurrentUser, database: Db):
    return service.notifications(database, user)


@router.post("/notifications/read")
def mark_read(body: schemas.ReadIn, user: CurrentUser, database: Db):
    return service.mark_read(database, user, body.ids)


# ---- circles (static paths before /{circle_id}) ----------------------------------------------
@router.get("/circles", response_model=schemas.MyCircles)
def my_circles(user: CurrentUser, database: Db):
    return service.circles_mine(database, user)


@router.get("/circles/discover", response_model=list[schemas.CircleCard])
def discover_circles(user: CurrentUser, database: Db, limit: Limit = 20, offset: Offset = 0):
    return service.circles_discover(database, user, limit, offset)


@router.post("/circles", status_code=201)
def create_circle(body: schemas.CircleIn, user: CurrentUser, database: Db):
    return service.circle_create(database, user, body)


@router.post("/circles/requests/{request_id}/approve")
def approve(request_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.circle_request(database, user, request_id, True)


@router.post("/circles/requests/{request_id}/deny")
def deny(request_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.circle_request(database, user, request_id, False)


@router.delete("/circles/members/{member_id}")
def remove_member(
    member_id: uuid.UUID, user: CurrentUser, database: Db, ban: Annotated[bool, Query()] = False
):
    return service.circle_member_remove(database, user, member_id, ban)


@router.post("/circles/members/{member_id}/role")
def set_role(member_id: uuid.UUID, body: schemas.RoleIn, user: CurrentUser, database: Db):
    return service.circle_member_role(database, user, member_id, body.role)


@router.get("/circles/{circle_id}", response_model=schemas.CircleDetail)
def get_circle(circle_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.circle_get(database, user, circle_id)


@router.patch("/circles/{circle_id}")
def update_circle(circle_id: uuid.UUID, body: schemas.CircleIn, user: CurrentUser, database: Db):
    return service.circle_update(database, user, circle_id, body)


@router.delete("/circles/{circle_id}")
def delete_circle(circle_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.circle_delete(database, user, circle_id)


@router.post("/circles/{circle_id}/join", response_model=schemas.CircleJoin)
def join_circle(circle_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.circle_join(database, user, circle_id)


@router.post("/circles/{circle_id}/leave", response_model=schemas.CircleJoin)
def leave_circle(circle_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.circle_leave(database, user, circle_id)
