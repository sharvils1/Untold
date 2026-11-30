from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.profiles import service
from app.profiles.schemas import InterestOut, ProfileOut, ProfileUpdate

router = APIRouter(prefix="/api", tags=["profiles"])

CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]


@router.get("/me", response_model=ProfileOut)
def get_me(user: CurrentUser, database: Db) -> ProfileOut:
    """The caller's own profile. The user id comes only from the verified token: no parameter,
    header or body can select another user, and row-level security enforces it again."""
    return service.get_my_profile(database, user)


@router.put("/me/profile", response_model=ProfileOut)
def put_my_profile(body: ProfileUpdate, user: CurrentUser, database: Db) -> ProfileOut:
    """Save onboarding (display name, introduction, interests) on the caller's own profile."""
    return service.save_my_profile(database, user, body)


@router.get("/interests", response_model=list[InterestOut])
def list_interests(_: CurrentUser) -> list[InterestOut]:
    return service.interest_catalog()
