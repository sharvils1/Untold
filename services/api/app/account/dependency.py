"""FastAPI dependency `get_auth_admin`: built lazily from the environment and replaceable in tests
through `app.state.auth_admin`. `None` means the service role key is not configured."""

import logging
import threading

from fastapi import Request

from app.account.admin import AuthAdmin, SupabaseAuthAdmin
from app.config import ConfigError, get_supabase_settings

log = logging.getLogger("app.account")
_lock = threading.Lock()
_UNSET = object()


def get_auth_admin(request: Request) -> AuthAdmin | None:
    state = request.app.state
    existing = getattr(state, "auth_admin", _UNSET)
    if existing is not _UNSET:
        return existing
    with _lock:
        if getattr(state, "auth_admin", _UNSET) is _UNSET:
            try:
                s = get_supabase_settings()
                state.auth_admin = SupabaseAuthAdmin(
                    s.supabase_url, s.supabase_service_role_key.get_secret_value()
                )
            except ConfigError:
                log.info("account deletion not configured")
                state.auth_admin = None
        return state.auth_admin
