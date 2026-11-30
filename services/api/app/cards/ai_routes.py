import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.cards import ai_service
from app.cards.ai_schemas import (
    AcceptIn,
    AcceptOut,
    CreateIn,
    CreateOut,
    DecisionOut,
    PreviewIn,
    PreviewOut,
    ProposalList,
    ProposalOut,
)
from app.db.dependency import get_database
from app.db.pool import Database
from app.imagegen.dependency import AIContext, get_ai

router = APIRouter(prefix="/api/cards/ai", tags=["cards-ai"])
CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]
Ai = Annotated[AIContext, Depends(get_ai)]


@router.post("/preview", response_model=PreviewOut)
def preview(body: PreviewIn, user: CurrentUser, database: Db, ai: Ai):
    """Exactly what would be sent to the provider. Calls no provider."""
    return ai_service.preview(database, user, ai, body)


@router.post("/proposals", response_model=CreateOut, status_code=status.HTTP_201_CREATED)
def create(body: CreateIn, user: CurrentUser, database: Db, ai: Ai):
    """The only call that sends anything to the provider. Needs the confirmed payload hash."""
    return ai_service.create(database, user, ai, body)


@router.get("/proposals", response_model=ProposalList)
def list_proposals(
    user: CurrentUser,
    database: Db,
    status_: Annotated[
        Literal["proposed", "accepted", "rejected"] | None, Query(alias="status")
    ] = None,
):
    return ai_service.list_proposals(database, user, status_)


@router.get("/proposals/{proposal_id}", response_model=ProposalOut)
def get_proposal(proposal_id: uuid.UUID, user: CurrentUser, database: Db):
    return ai_service.get_proposal(database, user, proposal_id)


@router.post("/proposals/{proposal_id}/accept", response_model=AcceptOut)
def accept(proposal_id: uuid.UUID, body: AcceptIn, user: CurrentUser, database: Db):
    return ai_service.accept(database, user, proposal_id, body)


@router.post("/proposals/{proposal_id}/reject", response_model=DecisionOut)
def reject(proposal_id: uuid.UUID, user: CurrentUser, database: Db, response: Response):
    return ai_service.reject(database, user, proposal_id)
