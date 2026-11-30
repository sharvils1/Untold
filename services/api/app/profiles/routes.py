from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.profiles import repository
from app.profiles.schemas import ProfileOut

router = APIRouter(prefix="/api", tags=["profiles"])


@router.get("/me", response_model=ProfileOut)
def get_me(
    user: Annotated[AuthUser, Depends(current_user)],
    database: Annotated[Database, Depends(get_database)],
) -> ProfileOut:
    """The caller's own profile. The user id comes only from the verified token: no parameter,
    header or body can select another user, and row-level security enforces it again."""
    with database.session(user) as conn:
        profile = repository.get_profile(conn, user.user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile
