"""FastAPI dependency `get_ai`: provider, settings and image store, built lazily and replaceable.

Tests (and any alternative deployment) set `app.state.ai` to an `AIContext`. Without it the context
is built from the environment on first use. A missing or invalid configuration yields a context
with no provider: the features report `not_configured` and everything else keeps working.
"""

import logging
import threading
from dataclasses import dataclass

from fastapi import Request

from app.config import AISettings, ConfigError, get_ai_settings, get_supabase_settings
from app.imagegen.openai_provider import OpenAIProvider
from app.imagegen.provider import AIProvider
from app.imagegen.storage import ImageStore, SupabaseImageStore

log = logging.getLogger("app.imagegen")
_build_lock = threading.Lock()


@dataclass
class AIContext:
    settings: AISettings
    provider: AIProvider | None
    store: ImageStore | None

    @property
    def text_available(self) -> bool:
        return self.provider is not None and self.provider.text_available

    @property
    def image_available(self) -> bool:
        return (
            self.provider is not None and self.provider.image_available and (self.store is not None)
        )


def build_context() -> AIContext:
    try:
        settings = get_ai_settings()
    except ConfigError as e:
        log.error("ai not configured: %s", [name for name, _ in e.problems])  # names only
        # Defaults only. Building from the environment again would raise the same error.
        return AIContext(AISettings.model_construct(), None, None)
    provider = OpenAIProvider(settings) if settings.openai_api_key is not None else None
    store: ImageStore | None = None
    try:
        supabase = get_supabase_settings()
        store = SupabaseImageStore(
            supabase.supabase_url, supabase.supabase_service_role_key.get_secret_value()
        )
    except ConfigError:
        log.info("image storage not configured")
    return AIContext(settings, provider, store)


def get_ai(request: Request) -> AIContext:
    state = request.app.state
    existing = getattr(state, "ai", None)
    if existing is not None:
        return existing
    with _build_lock:
        if getattr(state, "ai", None) is None:
            state.ai = build_context()
        return state.ai
