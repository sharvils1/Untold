"""Authentication errors. `reason` is a fixed code and never contains token or key material."""


class AuthError(Exception):
    """The caller could not be authenticated (HTTP 401)."""

    status = 401
    code = "unauthenticated"
    public_message = "Authentication required"

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


class AuthUnavailable(AuthError):
    """Verification could not be established (HTTP 503). Fails closed."""

    status = 503
    code = "auth_unavailable"
    public_message = "Authentication is temporarily unavailable"
