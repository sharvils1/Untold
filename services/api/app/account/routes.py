from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict

from app.account import service
from app.account.admin import AuthAdmin
from app.account.dependency import get_auth_admin
from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.imagegen.dependency import AIContext, get_ai

router = APIRouter(prefix="/api/account", tags=["account"])
CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]


class DeleteAccountIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: bool = False
    phrase: str = ""


@router.post("/delete", status_code=204)
def delete_account(
    body: DeleteAccountIn,
    user: CurrentUser,
    database: Db,
    ai: Annotated[AIContext, Depends(get_ai)],
    admin: Annotated[AuthAdmin | None, Depends(get_auth_admin)],
):
    """Permanently delete the signed-in user's account and everything attached to it."""
    service.delete_account(database, user, ai, admin, body.confirm, body.phrase)
    return Response(status_code=204)
