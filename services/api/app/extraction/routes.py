import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.errors import ApiError
from app.extraction import imports, service
from app.extraction.providers import ProviderId
from app.extraction.schemas import (
    DeleteResult,
    ExtractionReview,
    ExtractionSummary,
    ImportIn,
    ImportResult,
    PromptOut,
    ProviderOut,
)

MAX_BODY_BYTES = 262_144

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


def _limit_body(request: Request) -> None:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise ApiError("payload_too_large", "That response is too large to import.", 413)


@router.post(
    "/imports",
    response_model=ImportResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_limit_body)],
)
def import_response(body: ImportIn, response: Response, user: CurrentUser, database: Db):
    """Import one pasted chunk. Retrying an identical chunk returns 200 `already_imported`."""
    result = imports.import_response(database, user, body)
    if result.status == "already_imported":
        response.status_code = status.HTTP_200_OK
    return result


@router.get("/imports", response_model=list[ExtractionSummary])
def list_imports(user: CurrentUser, database: Db):
    return imports.list_imports(database, user)


@router.get("/imports/{extraction_id}", response_model=ExtractionReview)
def get_import(extraction_id: uuid.UUID, user: CurrentUser, database: Db):
    return imports.get_import(database, user, extraction_id)


@router.delete("/imports/{extraction_id}", response_model=DeleteResult)
def delete_import(extraction_id: uuid.UUID, user: CurrentUser, database: Db):
    """Permanently delete one of the caller's imports. A second delete is a 404."""
    return imports.delete_import(database, user, extraction_id)
