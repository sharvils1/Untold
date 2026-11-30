from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.extraction import service
from app.extraction.providers import ProviderId
from app.extraction.schemas import PromptOut, ProviderOut

router = APIRouter(prefix="/api/extraction", tags=["extraction"])

CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]


@router.get("/providers", response_model=list[ProviderOut])
def list_providers(_: CurrentUser) -> list[ProviderOut]:
    return service.list_providers()


@router.get("/prompt", response_model=PromptOut)
def get_prompt(provider: ProviderId, user: CurrentUser, database: Db) -> PromptOut:
    """A personalised extraction prompt for the caller. Nothing is sent to any provider."""
    return service.issue_prompt(database, user, provider)
