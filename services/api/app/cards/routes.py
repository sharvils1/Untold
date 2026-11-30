import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.cards import service
from app.cards.schemas import (
    CardList,
    CardOut,
    DeleteOut,
    EditIn,
    GenerateIn,
    GenerateOut,
    Provenance,
    RegenerateIn,
    RegenerateOut,
    RevisionOut,
    RevisionSummary,
)
from app.db.dependency import get_database
from app.db.pool import Database

router = APIRouter(prefix="/api/cards", tags=["cards"])
CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]


@router.get("", response_model=CardList)
def list_cards(user: CurrentUser, database: Db):
    return service.list_cards(database, user)


@router.post("/generate", response_model=GenerateOut)
def generate(body: GenerateIn, user: CurrentUser, database: Db, response: Response):
    """Make cards from the confirmed identity. Reads the identity, never changes it."""
    result, created = service.generate(database, user, body)
    if created:
        response.status_code = status.HTTP_201_CREATED
    return result


@router.get("/{card_id}", response_model=CardOut)
def get_card(card_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.get_card(database, user, card_id)


@router.get("/{card_id}/provenance", response_model=Provenance)
def provenance(card_id: uuid.UUID, user: CurrentUser, database: Db):
    """Owner-only: live evidence for each claim on the card."""
    return service.provenance(database, user, card_id)


@router.get("/{card_id}/revisions", response_model=list[RevisionSummary])
def revisions(card_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.list_revisions(database, user, card_id)


@router.get("/{card_id}/revisions/{revision}", response_model=RevisionOut)
def revision(card_id: uuid.UUID, revision: int, user: CurrentUser, database: Db):
    return service.get_revision(database, user, card_id, revision)


@router.patch("/{card_id}", response_model=CardOut)
def edit(card_id: uuid.UUID, body: EditIn, user: CurrentUser, database: Db):
    return service.edit(database, user, card_id, body)


@router.post("/{card_id}/regenerate", response_model=RegenerateOut)
def regenerate(card_id: uuid.UUID, body: RegenerateIn, user: CurrentUser, database: Db):
    return service.regenerate(database, user, card_id, body)


@router.delete("/{card_id}", response_model=DeleteOut)
def delete(card_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.delete(database, user, card_id)
