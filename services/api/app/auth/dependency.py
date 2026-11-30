"""FastAPI dependency `current_user`.

The verifier is built lazily on the first protected request, so the API (and /api/health)
start without any Supabase configuration. If auth cannot be configured the dependency
fails closed with 503, never open.
"""

import logging
import threading

from fastapi import Request

from app.auth import verifier as verifier_module
from app.auth.errors import AuthError, AuthUnavailable
from app.auth.verifier import AuthUser, TokenVerifier
from app.config import ConfigError, get_auth_settings

log = logging.getLogger("app.auth")
_build_lock = threading.Lock()


def _bearer_token(request: Request) -> str:
    header = request.headers.get("authorization")
    if not header:
        raise AuthError("missing_header")
    parts = header.split(" ")
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise AuthError("bad_scheme")
    return parts[1]


def _verifier(request: Request) -> TokenVerifier:
    state = request.app.state
    existing = getattr(state, "token_verifier", None)
    if existing is not None:
        return existing
    with _build_lock:
        existing = getattr(state, "token_verifier", None)
        if existing is not None:
            return existing
        try:
            built = verifier_module.build_verifier(get_auth_settings())
        except ConfigError as e:
            # Variable names only (never values) so operators can fix the configuration.
            log.error("auth not configured: %s", [name for name, _ in e.problems])
            raise AuthUnavailable("not_configured") from None
        state.token_verifier = built
        return built


def current_user(request: Request) -> AuthUser:
    """Authenticate the request from its Bearer token. The user id comes only from the token."""
    try:
        token = _bearer_token(request)
        return _verifier(request).verify(token)
    except AuthUnavailable as e:
        log.warning("auth unavailable reason=%s", e.reason)
        raise
    except AuthError as e:
        log.info("auth rejected reason=%s", e.reason)
        raise
