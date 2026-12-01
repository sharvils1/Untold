"""LOCAL TEST DOUBLE of the Supabase Auth (GoTrue) HTTP API. It is NOT Supabase.

It implements only the calls `@supabase/supabase-js` makes for password sign-up, sign-in, token
refresh, user lookup, sign-out and the signing-key endpoint, so the real client and the real API
verifier can be exercised end to end without Docker or a Supabase project. Response shapes follow
the public GoTrue API but have NOT been compared against a live project: that is still pending.

Behaviour switches (test only):
- emails ending in `@confirm.test` need email confirmation: sign-up returns a user and no session.
- passwords shorter than 6 characters are rejected (the Supabase default minimum).
- tokens are ES256 signed with a key generated at start-up, published at the JWKS endpoint.

Users are written to `auth.users` of the throwaway PostgreSQL, so the real signup trigger from
migration 0001 creates the profile.
"""

import json
import secrets
import time
import uuid
from datetime import UTC, datetime

import jwt
import psycopg
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from jwt.algorithms import ECAlgorithm

TOKEN_TTL = 3600
SERVICE_KEY = "test-service-key"  # the double's own admin credential; not a real key


def _iso() -> str:
    return datetime.now(UTC).isoformat()


def create_fake_auth(base_url: str, admin_dsn: str, ttl: int = TOKEN_TTL) -> FastAPI:
    issuer = f"{base_url.rstrip('/')}/auth/v1"
    private = ec.generate_private_key(ec.SECP256R1())
    kid = "fake-es256-1"
    jwk = {
        **ECAlgorithm.to_jwk(private.public_key(), as_dict=True),
        "kid": kid, "alg": "ES256", "use": "sig", "key_ops": ["verify"],
    }  # fmt: skip
    users: dict[str, dict] = {}  # email -> {id, password, meta, created_at}
    refresh_tokens: dict[str, str] = {}  # refresh token -> user id
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
        expose_headers=["*"],
    )  # fmt: skip

    def error(status: int, code: str, msg: str) -> JSONResponse:
        return JSONResponse({"code": status, "error_code": code, "msg": msg}, status_code=status)

    def user_json(u: dict) -> dict:
        return {
            "id": u["id"], "aud": "authenticated", "role": "authenticated", "email": u["email"],
            "email_confirmed_at": u.get("confirmed_at"), "phone": "",
            "confirmed_at": u.get("confirmed_at"), "last_sign_in_at": _iso(),
            "app_metadata": {"provider": "email", "providers": ["email"]},
            "user_metadata": u["meta"], "identities": [], "created_at": u["created_at"],
            "updated_at": u["created_at"], "is_anonymous": False,
        }  # fmt: skip

    def session_for(u: dict) -> dict:
        now = int(time.time())
        claims = {
            "iss": issuer, "aud": "authenticated", "sub": u["id"], "iat": now, "exp": now + ttl,
            "email": u["email"], "phone": "", "role": "authenticated", "aal": "aal1",
            "amr": [{"method": "password", "timestamp": now}], "session_id": str(uuid.uuid4()),
            "app_metadata": {"provider": "email", "providers": ["email"]},
            "user_metadata": u["meta"], "is_anonymous": False,
        }  # fmt: skip
        access = jwt.encode(claims, private, algorithm="ES256", headers={"kid": kid})
        refresh = secrets.token_urlsafe(24)
        refresh_tokens[refresh] = u["id"]
        return {
            "access_token": access, "token_type": "bearer", "expires_in": ttl,
            "expires_at": now + ttl, "refresh_token": refresh, "user": user_json(u),
        }  # fmt: skip

    def by_id(user_id: str) -> dict | None:
        return next((u for u in users.values() if u["id"] == user_id), None)

    def bearer_subject(request: Request) -> str | None:
        header = request.headers.get("authorization", "")
        if not header.lower().startswith("bearer "):
            return None
        try:
            claims = jwt.decode(
                header[7:], private.public_key(), algorithms=["ES256"], audience="authenticated",
                issuer=issuer,
            )  # fmt: skip
        except jwt.PyJWTError:
            return None
        return claims["sub"]

    @app.get("/auth/v1/.well-known/jwks.json")
    def jwks() -> dict:
        return {"keys": [jwk]}

    @app.post("/auth/v1/signup")
    async def signup(request: Request):
        body = await request.json()
        email = str(body.get("email", "")).strip().lower()
        password = str(body.get("password", ""))
        meta = body.get("data") if isinstance(body.get("data"), dict) else {}
        if "@" not in email:
            return error(
                422, "validation_failed", "Unable to validate email address: invalid format"
            )
        if len(password) < 6:
            return error(422, "weak_password", "Password should be at least 6 characters.")
        if email in users:
            return error(422, "user_already_exists", "User already registered")
        user = {"id": str(uuid.uuid4()), "email": email, "password": password, "meta": meta,
                "created_at": _iso()}  # fmt: skip
        needs_confirmation = email.endswith("@confirm.test")
        if not needs_confirmation:
            user["confirmed_at"] = _iso()
        users[email] = user
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            conn.execute(
                "insert into auth.users (id, email, raw_user_meta_data) values (%s, %s, %s::jsonb)",
                [user["id"], email, json.dumps(meta)],
            )
        return user_json(user) if needs_confirmation else session_for(user)

    @app.post("/auth/v1/token")
    async def token(request: Request, grant_type: str = ""):
        body = await request.json()
        if grant_type == "password":
            u = users.get(str(body.get("email", "")).strip().lower())
            if u is None or u["password"] != body.get("password"):
                return error(400, "invalid_credentials", "Invalid login credentials")
            if not u.get("confirmed_at"):
                return error(400, "email_not_confirmed", "Email not confirmed")
            return session_for(u)
        if grant_type == "refresh_token":
            user_id = refresh_tokens.pop(str(body.get("refresh_token", "")), None)
            u = by_id(user_id) if user_id else None
            if u is None:
                return error(400, "refresh_token_not_found", "Invalid Refresh Token")
            return session_for(u)
        return error(400, "validation_failed", "unsupported grant_type")

    @app.get("/auth/v1/user")
    def get_user(request: Request):
        subject = bearer_subject(request)
        u = by_id(subject) if subject else None
        if u is None:
            return error(401, "bad_jwt", "invalid JWT")
        return user_json(u)

    @app.post("/auth/v1/logout")
    def logout(request: Request) -> Response:
        if bearer_subject(request) is None:
            return error(401, "bad_jwt", "invalid JWT")
        return Response(status_code=204)

    @app.delete("/auth/v1/admin/users/{user_id}")
    def admin_delete_user(user_id: str, request: Request) -> Response:
        """The admin API needs the service key, never a user token (the real one checks too)."""
        if request.headers.get("authorization") != f"Bearer {SERVICE_KEY}":
            return error(403, "not_admin", "User not allowed")
        u = by_id(user_id)
        if u is None:
            return error(404, "user_not_found", "User not found")
        users.pop(u["email"], None)
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            conn.execute("delete from auth.users where id = %s", [user_id])
        return Response(status_code=200)

    @app.get("/_test/health")
    def health() -> dict:
        return {"status": "ok", "double": "fake-supabase-auth"}

    return app
