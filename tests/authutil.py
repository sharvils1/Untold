"""Test helpers: locally generated signing keys, JWKS documents and hand-built tokens.

No real Supabase key or token is used anywhere in these helpers.
"""

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from functools import cache

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from jwt.algorithms import ECAlgorithm, RSAAlgorithm

from app.auth.jwks import JwksProvider
from app.auth.verifier import TokenVerifier

ISSUER = "https://proj.supabase.co/auth/v1"
AUDIENCE = "authenticated"
SUB = "11111111-2222-4333-8444-555555555555"


@dataclass(frozen=True)
class SigningKey:
    kid: str
    alg: str
    private: object
    jwk: dict  # public JWK as it would appear in a JWKS


@cache
def ec_key(kid: str = "ec-1", curve: str = "P-256") -> SigningKey:
    c = {"P-256": ec.SECP256R1(), "P-384": ec.SECP384R1()}[curve]
    private = ec.generate_private_key(c)
    jwk = ECAlgorithm.to_jwk(private.public_key(), as_dict=True)
    alg = "ES256" if curve == "P-256" else "ES384"
    return SigningKey(kid, alg, private, {**jwk, "kid": kid, "use": "sig", "alg": alg})


@cache
def rsa_key(kid: str = "rsa-1", bits: int = 2048) -> SigningKey:
    private = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    jwk = RSAAlgorithm.to_jwk(private.public_key(), as_dict=True)
    return SigningKey(kid, "RS256", private, {**jwk, "kid": kid, "use": "sig", "alg": "RS256"})


def jwks_document(*keys: SigningKey, extra: list | None = None) -> bytes:
    return json.dumps({"keys": [k.jwk for k in keys] + (extra or [])}).encode()


def make_claims(**overrides) -> dict:
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": SUB,
        "exp": now + 3600,
        "iat": now,
        "email": "user@example.com",
        "role": "authenticated",
    }
    for k, v in overrides.items():
        if v is None:
            claims.pop(k, None)
        else:
            claims[k] = v
    return claims


def sign(claims: dict, key: SigningKey, *, alg: str | None = None, kid: str | None = ...) -> str:
    headers = {} if kid is None else {"kid": key.kid if kid is ... else kid}
    return jwt.encode(claims, key.private, algorithm=alg or key.alg, headers=headers)


def b64(data: bytes | dict) -> str:
    raw = data if isinstance(data, bytes) else json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def unb64(segment: str) -> bytes:
    return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))


def unsigned(claims: dict, *, kid: str | None = None, alg: str = "none") -> str:
    header = {"alg": alg, "typ": "JWT"} | ({"kid": kid} if kid else {})
    return f"{b64(header)}.{b64(claims)}."


def hs256_manual(claims: dict, secret: bytes, *, kid: str | None = None) -> str:
    """Hand-built HS256 token. Used for algorithm-confusion tests (PyJWT refuses PEM secrets)."""
    header = {"alg": "HS256", "typ": "JWT"} | ({"kid": kid} if kid else {})
    signing_input = f"{b64(header)}.{b64(claims)}".encode()
    sig = hmac.new(secret, signing_input, hashlib.sha256).digest()
    return f"{signing_input.decode()}.{b64(sig)}"


def public_pem(key: SigningKey) -> bytes:
    return key.private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )


class FakeFetch:
    """Stand-in for the JWKS HTTP fetch. Counts calls; can change content or fail."""

    def __init__(self, payload: bytes | Exception):
        self.payload = payload
        self.calls = 0

    def __call__(self, url: str) -> bytes:
        self.calls += 1
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class Clock:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def make_verifier(
    *keys: SigningKey,
    algorithms: tuple[str, ...] = ("ES256",),
    fetch: FakeFetch | None = None,
    clock: Clock | None = None,
    **jwks_kwargs,
) -> tuple[TokenVerifier, FakeFetch, Clock]:
    fetch = fetch or FakeFetch(jwks_document(*keys))
    clock = clock or Clock()
    provider = JwksProvider(
        "https://proj.supabase.co/auth/v1/.well-known/jwks.json",
        fetch=fetch,
        clock=clock,
        **jwks_kwargs,
    )
    verifier = TokenVerifier(issuer=ISSUER, audience=AUDIENCE, algorithms=algorithms, jwks=provider)
    return verifier, fetch, clock
