import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.reconciliation import service
from app.reconciliation.schemas import DecisionIn, GroupOut, ReconciliationView, RunResult

router = APIRouter(prefix="/api/reconciliation", tags=["reconciliation"])
CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]


@router.post("/runs", response_model=RunResult, status_code=status.HTTP_201_CREATED)
def create_run(response: Response, user: CurrentUser, database: Db):
    """Reconcile the caller's discoveries. Unchanged inputs return the latest run with 200."""
    result = service.create_run(database, user)
    if result.status == "unchanged":
        response.status_code = status.HTTP_200_OK
    return result


@router.get("/latest", response_model=ReconciliationView)
def latest(user: CurrentUser, database: Db):
    return service.get_latest(database, user)


@router.post("/groups/{group_id}/decisions", response_model=GroupOut)
def decide(group_id: uuid.UUID, body: DecisionIn, user: CurrentUser, database: Db):
    """Record the caller's decision about one group. It never creates a confirmed identity."""
    return service.decide(database, user, group_id, body)
