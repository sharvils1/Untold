"""Token verification. Trust never comes from the token itself.

The accepted algorithms come from configuration. The header `alg` must be on that list, and
the key comes from our own JWKS cache (or the configured shared secret in legacy hs256 mode).
Signature verification is always on. `none` is never accepted.
"""

import uuid
from dataclasses import dataclass

import jwt
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from jwt import PyJWK

from app.auth.errors import AuthError
from app.auth.jwks import Fetch, JwksProvider
from app.config import AuthSettings

MAX_TOKEN_CHARS = 8192
LEEWAY_SECONDS = 10
REQUIRED_CLAIMS = ["exp", "sub", "iss", "aud"]

_REASONS: list[tuple[type[Exception], str]] = [
    (jwt.ExpiredSignatureError, "expired"),
    (jwt.ImmatureSignatureError, "not_yet_valid"),
    (jwt.InvalidAudienceError, "bad_audience"),
    (jwt.InvalidIssuerError, "bad_issuer"),
    (jwt.InvalidSignatureError, "bad_signature"),
    (jwt.MissingRequiredClaimError, "missing_claim"),
    (jwt.DecodeError, "malformed"),
]


@dataclass(frozen=True)
class AuthUser:
    user_id: uuid.UUID
    email: str | None = None


def _key_matches(alg: str, key: PyJWK) -> bool:
    public = key.key
    if alg == "ES256":
        return isinstance(public, ec.EllipticCurvePublicKey) and public.curve.name == "secp256r1"
    if alg == "RS256":
        return isinstance(public, rsa.RSAPublicKey) and public.key_size >= 2048
    return False


class TokenVerifier:
    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        algorithms: tuple[str, ...],
        jwks: JwksProvider | None = None,
        shared_secret: str | None = None,
        leeway: int = LEEWAY_SECONDS,
    ):
        if (jwks is None) == (shared_secret is None):
            raise ValueError("configure exactly one of jwks or shared_secret")
        if shared_secret is not None and algorithms != ("HS256",):
            raise ValueError("shared secret mode accepts HS256 only")
        if jwks is not None and (not algorithms or set(algorithms) - {"ES256", "RS256"}):
            raise ValueError("jwks mode accepts ES256 and RS256 only")
        self._issuer, self._audience, self._algorithms = issuer, audience, algorithms
        self._jwks, self._secret, self._leeway = jwks, shared_secret, leeway

    def verify(self, token: str) -> AuthUser:
        """Return the authenticated user or raise AuthError / AuthUnavailable."""
        if not isinstance(token, str) or not token or len(token) > MAX_TOKEN_CHARS:
            raise AuthError("malformed")
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError:
            raise AuthError("malformed") from None
        alg = header.get("alg")
        if not isinstance(alg, str) or alg not in self._algorithms:
            raise AuthError("alg_not_allowed")

        if self._jwks is not None:
            kid = header.get("kid")
            if not isinstance(kid, str) or not kid:
                raise AuthError("missing_kid")
            jwk = self._jwks.get_key(kid)
            if not _key_matches(alg, jwk):
                raise AuthError("key_alg_mismatch")
            key: object = jwk.key
        else:
            key = self._secret

        try:
            claims = jwt.decode(
                token,
                key=key,  # type: ignore[arg-type]
                algorithms=[alg],
                audience=self._audience,
                issuer=self._issuer,
                leeway=self._leeway,
                options={"require": REQUIRED_CLAIMS, "verify_signature": True},
            )
        except jwt.PyJWTError as e:
            raise AuthError(next((r for t, r in _REASONS if isinstance(e, t)), "invalid")) from None

        try:
            user_id = uuid.UUID(str(claims["sub"]))
        except ValueError:
            raise AuthError("bad_subject") from None
        email = claims.get("email")
        return AuthUser(user_id=user_id, email=email if isinstance(email, str) else None)


def build_verifier(settings: AuthSettings, fetch: Fetch | None = None) -> TokenVerifier:
    if settings.supabase_auth_mode == "hs256":
        assert settings.supabase_jwt_secret is not None  # enforced by AuthSettings
        return TokenVerifier(
            issuer=settings.issuer,
            audience=settings.supabase_jwt_audience,
            algorithms=("HS256",),
            shared_secret=settings.supabase_jwt_secret.get_secret_value(),
        )
    return TokenVerifier(
        issuer=settings.issuer,
        audience=settings.supabase_jwt_audience,
        algorithms=settings.algorithms,
        jwks=JwksProvider(settings.jwks_url, fetch=fetch),
    )
