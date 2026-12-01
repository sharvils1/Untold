import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database

router = APIRouter(prefix="/api", tags=["health"])
_PROBE = AuthUser(user_id=uuid.UUID(int=0))  # the nil id: no real account has it


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness probe. Public, no auth, returns no configuration values."""
    return {"status": "ok"}


@router.get("/ready")
def ready(database: Annotated[Database, Depends(get_database)]) -> dict[str, str]:
    """Readiness probe. Proves the login role in DATABASE_URL can reach the database and switch to
    both `authenticated` and `anon`. Answers 503 (typed error, no detail) when it cannot. Reads no
    rows and returns no configuration values."""
    with database.session(_PROBE) as conn:
        conn.execute("select 1")
    with database.public_session() as conn:
        conn.execute("select 1")
    return {"status": "ready"}
