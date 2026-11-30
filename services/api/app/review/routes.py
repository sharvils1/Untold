import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.review import service
from app.review.schemas import DecisionIn, DiscoveryOut

router = APIRouter(prefix="/api/review", tags=["review"])

CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]


@router.patch("/discoveries/{discovery_id}", response_model=DiscoveryOut)
def decide(discovery_id: uuid.UUID, body: DecisionIn, user: CurrentUser, database: Db):
    """Confirm, reject or edit one of the caller's own discoveries."""
    return service.decide(database, user, discovery_id, body)
