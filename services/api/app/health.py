from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness probe. Public, no auth, returns no configuration values."""
    return {"status": "ok"}
