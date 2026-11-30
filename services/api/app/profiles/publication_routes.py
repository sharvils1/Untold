"""Routes for public profiles (spec 09). Thin: parse, call the service, return."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.imagegen.dependency import AIContext, get_ai
from app.profiles import publication_service as service
from app.profiles.publication_schemas import (
    ChoicesIn,
    HandleIn,
    PreviewOut,
    PublishIn,
    StateOut,
)

router = APIRouter(prefix="/api/me/public-profile", tags=["public-profile"])
public = APIRouter(prefix="/api/public/profiles", tags=["public"])

CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]
Ai = Annotated[AIContext, Depends(get_ai)]

# Revalidate on every request: an unpublish or a visibility change is never served from a cache.
REVALIDATE = "no-cache"
_NOSNIFF = {"X-Content-Type-Options": "nosniff"}


@router.get("", response_model=StateOut)
def get_state(user: CurrentUser, database: Db) -> StateOut:
    return service.get_state(database, user)


@router.put("/handle", response_model=StateOut)
def put_handle(body: HandleIn, user: CurrentUser, database: Db) -> StateOut:
    return service.set_handle(database, user, body.handle)


@router.post("/preview", response_model=PreviewOut)
def post_preview(body: ChoicesIn, user: CurrentUser, database: Db) -> PreviewOut:
    """The exact public body for these choices. Publishes nothing."""
    return service.preview(database, user, body)


@router.post("/publish", response_model=StateOut)
def post_publish(body: PublishIn, user: CurrentUser, database: Db) -> StateOut:
    return service.publish(database, user, body)


@router.post("/unpublish", response_model=StateOut)
def post_unpublish(user: CurrentUser, database: Db) -> StateOut:
    return service.unpublish(database, user)


def _matches(request: Request, etag: str) -> bool:
    header = request.headers.get("if-none-match", "")
    return any(part.strip().removeprefix("W/") == etag for part in header.split(","))


@public.get("/{handle}")
def get_public_profile(handle: str, request: Request, database: Db) -> Response:
    body, etag = service.read_public(database, handle)
    headers = {"ETag": etag, "Cache-Control": REVALIDATE, **_NOSNIFF}
    if _matches(request, etag):
        return Response(status_code=304, headers=headers)
    return Response(
        json.dumps(body, separators=(",", ":")),
        media_type="application/json",
        headers=headers,
    )


@public.get("/{handle}/avatar")
def get_public_avatar(handle: str, request: Request, database: Db, ai: Ai) -> Response:
    data, mime, etag = service.read_public_avatar(database, ai.store, handle)
    headers = {"ETag": etag, "Cache-Control": REVALIDATE, **_NOSNIFF}
    if _matches(request, etag):
        return Response(status_code=304, headers=headers)
    return Response(data, media_type=mime, headers=headers)
