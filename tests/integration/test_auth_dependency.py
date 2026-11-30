import logging
from typing import Annotated

import pytest
from authutil import FakeFetch, ec_key, jwks_document, make_claims, make_verifier, sign
from envutil import env
from fastapi import Depends
from fastapi.testclient import TestClient

from app.auth.dependency import current_user
from app.auth.errors import AuthUnavailable
from app.auth.verifier import AuthUser
from app.config import Settings, get_auth_settings
from app.main import create_app

KEY = ec_key("ec-1")
MARKER = "0123456789abcdef0123456789abcdef"


def build_app(verifier=None):
    app = create_app(Settings(_env_file=None, app_env="test"))

    def protected(user: Annotated[AuthUser, Depends(current_user)]):
        return {"user_id": str(user.user_id), "email": user.email}

    app.add_api_route("/protected", protected, methods=["GET"])
    if verifier is not None:
        app.state.token_verifier = verifier
    return app


@pytest.fixture
def client():
    verifier, _, _ = make_verifier(KEY)
    return TestClient(build_app(verifier))


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ---- success --------------------------------------------------------------------------------
def test_valid_token_authenticates(client):
    r = client.get("/protected", headers=bearer(sign(make_claims(), KEY)))
    assert r.status_code == 200
    assert r.json()["user_id"] == "11111111-2222-4333-8444-555555555555"


def test_scheme_is_case_insensitive(client):
    token = sign(make_claims(), KEY)
    assert client.get("/protected", headers={"Authorization": f"bearer {token}"}).status_code == 200


def test_client_supplied_user_id_is_ignored(client):
    token = sign(make_claims(), KEY)
    r = client.get(
        "/protected?user_id=evil&sub=evil",
        headers={**bearer(token), "X-User-Id": "evil"},
    )
    assert r.json()["user_id"] == "11111111-2222-4333-8444-555555555555"


# ---- 401 ------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": ""},
        {"Authorization": "Bearer"},
        {"Authorization": "Bearer "},
        {"Authorization": "Basic abc"},
        {"Authorization": "Bearer a b"},
        {"Authorization": "Token abc"},
        {"Authorization": "Bearer not.a.jwt"},
    ],
)
def test_missing_or_malformed_credentials_are_401(client, headers):
    r = client.get("/protected", headers=headers)
    assert r.status_code == 401
    assert r.json() == {"code": "unauthenticated", "message": "Authentication required"}
    assert r.headers["www-authenticate"] == "Bearer"


def test_expired_token_is_401(client):
    r = client.get("/protected", headers=bearer(sign(make_claims(exp=1), KEY)))
    assert r.status_code == 401 and r.json()["code"] == "unauthenticated"


def test_wrong_issuer_and_audience_are_401(client):
    for override in ({"iss": "https://evil.example/auth/v1"}, {"aud": "anon"}):
        r = client.get("/protected", headers=bearer(sign(make_claims(**override), KEY)))
        assert r.status_code == 401


def test_all_failure_responses_are_indistinguishable(client):
    """Callers cannot learn why a token failed."""
    bodies = {
        client.get("/protected", headers=bearer(t)).text
        for t in (
            sign(make_claims(exp=1), KEY),
            sign(make_claims(aud="x"), KEY),
            sign(make_claims(), ec_key("attacker"), kid="ec-1"),
            "garbage",
        )
    }
    assert len(bodies) == 1


# ---- fail closed (503) ----------------------------------------------------------------------
def test_jwks_outage_returns_503_not_200():
    verifier, fetch, _ = make_verifier(KEY)
    fetch.payload = RuntimeError("down")
    c = TestClient(build_app(verifier))
    r = c.get("/protected", headers=bearer(sign(make_claims(), KEY)))
    assert r.status_code == 503
    assert r.json()["code"] == "auth_unavailable"
    assert "www-authenticate" not in r.headers


def test_unconfigured_auth_returns_503_and_health_still_works():
    with env():
        c = TestClient(build_app())
        r = c.get("/protected", headers=bearer(sign(make_claims(), KEY)))
        assert r.status_code == 503 and r.json()["code"] == "auth_unavailable"
        assert c.get("/protected").status_code == 401  # no header: rejected before config is read
        assert c.get("/api/health").json() == {"status": "ok"}


def test_unconfigured_auth_does_not_leak_variable_values(caplog):
    with env(SUPABASE_URL="http://remote.example.com/" + MARKER):
        with caplog.at_level(logging.INFO, logger="app"):
            r = TestClient(build_app()).get("/protected", headers=bearer(sign(make_claims(), KEY)))
    assert r.status_code == 503
    assert MARKER not in caplog.text and MARKER not in r.text
    assert "SUPABASE_URL" in caplog.text  # names are logged, values are not


# ---- lazy verifier built from environment ---------------------------------------------------
def lazy_app(monkeypatch, fetch):
    monkeypatch.setattr("app.auth.jwks.http_fetch", fetch)
    monkeypatch.setattr(
        "app.auth.dependency.get_auth_settings", lambda: get_auth_settings(env_file=None)
    )
    return build_app()


def test_verifier_is_built_from_env_once_and_cached(monkeypatch):
    fetch = FakeFetch(jwks_document(KEY))
    with env(SUPABASE_URL="https://proj.supabase.co"):
        c = TestClient(lazy_app(monkeypatch, fetch))
        token = sign(make_claims(), KEY)
        assert c.get("/protected", headers=bearer(token)).status_code == 200
        assert c.get("/protected", headers=bearer(token)).status_code == 200
    assert fetch.calls == 1


def test_lazy_verifier_fails_closed_when_jwks_unreachable(monkeypatch):
    fetch = FakeFetch(AuthUnavailable("jwks_network"))
    with env(SUPABASE_URL="https://proj.supabase.co"):
        c = TestClient(lazy_app(monkeypatch, fetch))
        assert c.get("/protected", headers=bearer(sign(make_claims(), KEY))).status_code == 503


def test_hs256_requires_explicit_mode_end_to_end(monkeypatch):
    import jwt

    secret = "s" * 40
    token = jwt.encode(make_claims(), secret, algorithm="HS256")
    fetch = FakeFetch(jwks_document(KEY))
    with env(SUPABASE_URL="https://proj.supabase.co", SUPABASE_JWT_SECRET=secret):
        # secret present but mode not enabled: HS256 token must be refused
        c = TestClient(lazy_app(monkeypatch, fetch))
        assert c.get("/protected", headers=bearer(token)).status_code == 401
    with env(
        SUPABASE_URL="https://proj.supabase.co",
        SUPABASE_AUTH_MODE="hs256",
        SUPABASE_JWT_SECRET=secret,
    ):
        c = TestClient(lazy_app(monkeypatch, fetch))
        assert c.get("/protected", headers=bearer(token)).status_code == 200


# ---- no secrets or tokens in responses or logs ----------------------------------------------
def test_tokens_never_appear_in_responses_or_logs(client, caplog):
    bad = f"{MARKER}.{MARKER}.{MARKER}"
    good = sign(make_claims(), KEY)
    expired = sign(make_claims(exp=1), KEY)
    with caplog.at_level(logging.DEBUG, logger="app"):
        responses = [client.get("/protected", headers=bearer(t)) for t in (bad, good, expired)]
    for t, r in zip((bad, good, expired), responses, strict=True):
        assert t not in r.text and t not in str(dict(r.headers))
        assert t not in caplog.text
    assert "auth rejected reason=" in caplog.text


def test_health_needs_no_auth_configuration():
    with env():
        assert (
            TestClient(create_app(Settings(_env_file=None))).get("/api/health").status_code == 200
        )
