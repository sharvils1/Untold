import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.account.routes import router as account_router
from app.cards.ai_routes import router as cards_ai_router
from app.cards.routes import router as cards_router
from app.config import Settings, get_settings
from app.errors import register_error_handlers
from app.extraction.routes import router as extraction_router
from app.health import router as health_router
from app.identity.routes import router as identity_router
from app.imagegen.routes import avatars as avatars_router
from app.imagegen.routes import router as ai_router
from app.profiles.publication_routes import public as public_profiles_router
from app.profiles.publication_routes import router as publication_router
from app.profiles.routes import router as profiles_router
from app.reconciliation.routes import router as reconciliation_router
from app.review.routes import router as review_router
from app.social.routes import router as social_router

log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    db = getattr(app.state, "db", None)  # built lazily on first database-backed request
    if db is not None:
        db.close()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()  # raises ConfigError on invalid core config
    log.setLevel(settings.log_level)
    production = settings.app_env == "production"
    app = FastAPI(
        title="UNTOLD API",
        lifespan=lifespan,
        docs_url=None if production else "/api/docs",
        redoc_url=None,
        openapi_url=None if production else "/api/openapi.json",
    )
    register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(profiles_router)
    app.include_router(publication_router)
    app.include_router(public_profiles_router)
    app.include_router(extraction_router)
    app.include_router(review_router)
    app.include_router(reconciliation_router)
    app.include_router(identity_router)
    app.include_router(ai_router)
    app.include_router(avatars_router)
    app.include_router(cards_ai_router)  # before cards_router: static paths first
    app.include_router(cards_router)
    app.include_router(social_router)
    app.include_router(account_router)
    log.info(
        "Configuration loaded (app_env=%s, log_level=%s)", settings.app_env, settings.log_level
    )
    return app


app = create_app()
