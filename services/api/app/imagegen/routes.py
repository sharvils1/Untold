from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.imagegen import limits
from app.imagegen.dependency import AIContext, get_ai

router = APIRouter(prefix="/api/ai", tags=["ai"])
CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]
Ai = Annotated[AIContext, Depends(get_ai)]


class Feature(BaseModel):
    available: bool
    reason: str | None  # `not_configured` when it is off
    quota: dict[str, dict[str, int | None]]


class StatusOut(BaseModel):
    text: Feature
    image: Feature
    max_avatars: int
    photo_consent_version: str


def _quota(snap: dict[str, limits.Quota]) -> dict[str, dict[str, int | None]]:
    return {k: {"limit": q.limit, "used": q.used, "left": q.left} for k, q in snap.items()}


@router.get("/status", response_model=StatusOut)
def ai_status(user: CurrentUser, database: Db, ai: Ai) -> Any:
    """What AI features this server offers the caller. Calls no provider; shows no key or secret."""
    from app.imagegen.prompt import CONSENT_VERSION

    with database.session(user) as conn:
        text = limits.snapshot(conn, user.user_id, "text", ai.settings)
        image = limits.snapshot(conn, user.user_id, "image", ai.settings)
    return StatusOut(
        text=Feature(
            available=ai.text_available,
            reason=None if ai.text_available else "not_configured",
            quota=_quota(text),
        ),
        image=Feature(
            available=ai.image_available,
            reason=None if ai.image_available else "not_configured",
            quota=_quota(image),
        ),
        max_avatars=ai.settings.ai_max_avatars,
        photo_consent_version=CONSENT_VERSION,
    )
