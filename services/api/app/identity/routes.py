import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.identity import service
from app.identity.schemas import (
    AttributeDetail,
    AttributeOut,
    AuthorIn,
    EraseIn,
    EraseResult,
    IdentityView,
    PromotionIn,
    PromotionOut,
    PublicPreview,
    RevisionOut,
    SnapshotIn,
    SnapshotOut,
    SnapshotResult,
    SnapshotSummary,
    UpdateIn,
    VersionIn,
)
from app.imagegen import service as imagegen
from app.imagegen.dependency import AIContext, get_ai

router = APIRouter(prefix="/api/identity", tags=["identity"])
CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]


@router.get("", response_model=IdentityView)
def get_identity(user: CurrentUser, database: Db):
    return service.get_identity(database, user)


@router.post("/promotions", response_model=PromotionOut, status_code=status.HTTP_201_CREATED)
def promote(body: PromotionIn, user: CurrentUser, database: Db):
    """Put one explicitly decided reconciliation group into the identity."""
    return service.promote(database, user, body)


@router.post("/attributes", response_model=AttributeOut, status_code=status.HTTP_201_CREATED)
def author(body: AuthorIn, user: CurrentUser, database: Db):
    return service.author(database, user, body)


@router.get("/attributes/{attribute_id}", response_model=AttributeDetail)
def get_attribute(attribute_id: uuid.UUID, user: CurrentUser, database: Db):
    """Owner-only: includes live evidence from the linked discoveries."""
    return service.get_attribute(database, user, attribute_id)


@router.patch("/attributes/{attribute_id}", response_model=AttributeOut)
def update(attribute_id: uuid.UUID, body: UpdateIn, user: CurrentUser, database: Db):
    return service.update(database, user, attribute_id, body)


@router.post("/attributes/{attribute_id}/remove", response_model=AttributeOut)
def remove(attribute_id: uuid.UUID, body: VersionIn, user: CurrentUser, database: Db):
    return service.remove(database, user, attribute_id, body.expected_version)


@router.post("/attributes/{attribute_id}/restore", response_model=AttributeOut)
def restore(attribute_id: uuid.UUID, body: VersionIn, user: CurrentUser, database: Db):
    return service.restore(database, user, attribute_id, body.expected_version)


@router.get("/revisions", response_model=list[RevisionOut])
def revisions(user: CurrentUser, database: Db):
    return service.list_revisions(database, user)


@router.get("/snapshots", response_model=list[SnapshotSummary])
def snapshots(user: CurrentUser, database: Db):
    return service.list_snapshots(database, user)


@router.post("/snapshots", response_model=SnapshotResult)
def save_snapshot(body: SnapshotIn, user: CurrentUser, database: Db, response: Response):
    result = service.save_snapshot(database, user, body.expected_revision)
    if result.status == "created":
        response.status_code = status.HTTP_201_CREATED
    return result


@router.get("/snapshots/{snapshot_id}", response_model=SnapshotOut)
def get_snapshot(snapshot_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.get_snapshot(database, user, snapshot_id)


@router.get("/public-preview", response_model=PublicPreview)
def public_preview(user: CurrentUser, database: Db):
    """What an allowlist serializer would show other people. Owner-only; serves nobody else."""
    return service.public_preview(database, user)


@router.post("/erase", response_model=EraseResult)
def erase(
    body: EraseIn, user: CurrentUser, database: Db, ai: Annotated[AIContext, Depends(get_ai)]
):
    paths = imagegen.purge_storage(user, ai) if body.confirm else []  # objects first; may stop here
    result = service.erase(database, user, body.confirm)
    imagegen.confirm_deleted(database, user, paths)
    return result
