"""GET /api/me and the request-scoped database layer, on real PostgreSQL.

Verification level: PostgreSQL 17 + a Supabase auth shim (tests/integration/sql/supabase_shim.sql),
locally signed JWTs. NOT verified against real Supabase.
"""

import asyncio
import logging
import random
import re
import time
import uuid
from datetime import datetime
from pathlib import Path

import httpx
import psycopg
import pytest
from apiutil import KEY, Stack, add_user, bearer, build_app, db_settings, token_for
from authutil import make_claims, sign
from envutil import env
from fastapi.testclient import TestClient

from app.config import get_database_settings
from app.db.pool import Database

A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
C = uuid.UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
API_APP_DIR = Path(__file__).resolve().parents[2] / "services" / "api" / "app"


@pytest.fixture
def make_stack(pg_server, db):
    """Factory: an app wired to a real pool on a fresh migrated database with users A and B."""
    add_user(db, A, "Ada")
    add_user(db, B, "Bob")
    created: list[Database] = []

    def build(**pool_overrides) -> Stack:
        url = pg_server.app_url(db.info.dbname)
        database = Database(db_settings(url, **pool_overrides))
        created.append(database)
        database.pool.wait(timeout=10)
        app = build_app(database)
        return Stack(app, TestClient(app, raise_server_exceptions=False), database, db)

    yield build
    for d in created:
        d.close()


def profile(admin, uid):
    return admin.execute(
        "select display_name, updated_at from public.profiles where user_id=%s", [uid]
    ).fetchone()


# ---- 1. owner can retrieve their profile -----------------------------------------------------
def test_owner_retrieves_their_profile(make_stack):
    s = make_stack()
    r = s.client.get("/api/me", headers=bearer(token_for(A)))
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {
        "user_id", "display_name", "introduction", "interests", "onboarded_at",
        "created_at", "updated_at",
    }  # fmt: skip
    assert body["user_id"] == str(A) and body["display_name"] == "Ada"
    created, updated = s.admin.execute(
        "select created_at, updated_at from public.profiles where user_id=%s", [A]
    ).fetchone()
    assert datetime.fromisoformat(body["created_at"]) == created
    assert datetime.fromisoformat(body["updated_at"]) == updated


def test_profile_with_no_display_name_returns_null(make_stack):
    s = make_stack()
    add_user(s.admin, C, None)
    assert s.client.get("/api/me", headers=bearer(token_for(C))).json()["display_name"] is None


def test_user_without_a_profile_gets_404_and_nothing_else(make_stack):
    s = make_stack()
    add_user(s.admin, C, "Carol")
    s.admin.execute("delete from public.profiles where user_id=%s", [C])
    r = s.client.get("/api/me", headers=bearer(token_for(C)))
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert "Carol" not in r.text


# ---- 2. user A cannot retrieve user B --------------------------------------------------------
@pytest.mark.parametrize(
    "extra",
    [
        {"params": {"user_id": str(B)}},
        {"params": {"sub": str(B), "id": str(B), "userId": str(B)}},
        {"headers": {"X-User-Id": str(B), "X-Forwarded-User": str(B)}},
        {"headers": {"Cookie": f"user_id={B}"}},
    ],
)
def test_client_supplied_identity_is_ignored(make_stack, extra):
    s = make_stack()
    headers = bearer(token_for(A)) | extra.get("headers", {})
    r = s.client.get("/api/me", headers=headers, params=extra.get("params"))
    assert r.status_code == 200 and r.json()["user_id"] == str(A)
    assert "Bob" not in r.text


def test_other_users_data_never_appears_in_any_response(make_stack):
    s = make_stack()
    for uid, name, other in ((A, "Ada", "Bob"), (B, "Bob", "Ada")):
        r = s.client.get("/api/me", headers=bearer(token_for(uid)))
        assert r.json()["display_name"] == name and other not in r.text


def test_repository_returns_nothing_for_another_users_id_under_rls(make_stack):
    from app.auth.verifier import AuthUser
    from app.profiles.repository import get_profile

    s = make_stack()
    with s.database.session(AuthUser(A)) as conn:
        assert get_profile(conn, B) is None
        assert get_profile(conn, A).display_name == "Ada"


# ---- 3. user A cannot modify user B ----------------------------------------------------------
def test_user_cannot_modify_another_users_profile_through_a_request_session(make_stack):
    s = make_stack()
    before = profile(s.admin, B)
    r = s.client.post("/_t/update-other", params={"target": str(B)}, headers=bearer(token_for(A)))
    assert r.json() == {"rowcount": 0}
    assert profile(s.admin, B) == before


def test_unfiltered_update_in_a_request_touches_only_the_callers_row(make_stack):
    s = make_stack()
    r = s.client.post("/_t/update-all", headers=bearer(token_for(A)))
    assert r.json() == {"rowcount": 1}
    assert profile(s.admin, A)[0] == "Mass" and profile(s.admin, B)[0] == "Bob"


def test_owner_write_is_committed(make_stack):
    s = make_stack()
    before = profile(s.admin, A)[1]
    time.sleep(0.05)
    r = s.client.post("/_t/rename", params={"name": "Ada L"}, headers=bearer(token_for(A)))
    assert r.json() == {"rowcount": 1}
    name, updated = profile(s.admin, A)
    assert name == "Ada L" and updated > before


# ---- 4. missing and invalid tokens -----------------------------------------------------------
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer"},
        {"Authorization": "Bearer garbage"},
        {"Authorization": "Basic abc"},
        bearer(sign(make_claims(sub=str(A), exp=1), KEY)),
        bearer(sign(make_claims(sub=str(A), aud="other"), KEY)),
    ],
)
def test_missing_or_invalid_tokens_are_rejected_without_touching_the_database(make_stack, headers):
    s = make_stack()
    r = s.client.get("/api/me", headers=headers)
    assert r.status_code == 401 and r.json()["code"] == "unauthenticated"
    assert (
        s.database.pool.get_stats().get("requests_num", 0) == 0
    )  # no connection was even requested


# ---- 5. database unavailable -----------------------------------------------------------------
def unreachable_database(pg_server, db) -> Database:
    url = pg_server.app_url(db.info.dbname, port=pg_server.unused_port())
    return Database(db_settings(url, db_pool_min_size=0, db_pool_timeout=0.5, db_connect_timeout=1))


def test_unreachable_database_gives_a_controlled_503(pg_server, db, caplog):
    database = unreachable_database(pg_server, db)
    try:
        client = TestClient(build_app(database), raise_server_exceptions=False)
        with caplog.at_level(logging.DEBUG):
            r = client.get("/api/me", headers=bearer(token_for(A)))
        assert r.status_code == 503
        assert r.json() == {
            "code": "database_unavailable",
            "message": "The service is temporarily unavailable",
        }
        leaked = [pg_server._app_password, "app_login", "127.0.0.1", str(pg_server.port)]
        for secret in leaked:
            assert secret not in r.text and secret not in str(dict(r.headers))
        assert pg_server._app_password not in caplog.text
    finally:
        database.close()


def test_invalid_token_is_401_even_when_the_database_is_down(pg_server, db):
    database = unreachable_database(pg_server, db)
    try:
        client = TestClient(build_app(database), raise_server_exceptions=False)
        assert client.get("/api/me", headers=bearer("garbage")).status_code == 401
        assert database.pool.get_stats().get("requests_num", 0) == 0
    finally:
        database.close()


def test_unconfigured_database_gives_503_and_names_variables_only(caplog):
    with env():
        app = build_app()
        client = TestClient(app, raise_server_exceptions=False)
        with caplog.at_level(logging.INFO):
            r = client.get("/api/me", headers=bearer(token_for(A)))
    assert r.status_code == 503 and r.json()["code"] == "database_unavailable"
    assert "DATABASE_URL" in caplog.text
    assert getattr(app.state, "db", None) is None


def test_authentication_is_checked_before_the_database_is_configured_or_built():
    with env():  # no DATABASE_URL at all
        app = build_app()
        r = TestClient(app, raise_server_exceptions=False).get("/api/me", headers=bearer("garbage"))
    assert r.status_code == 401  # not 503: the caller is rejected first
    assert getattr(app.state, "db", None) is None


def test_pool_is_built_lazily_from_the_environment(pg_server, db, monkeypatch):
    add_user(db, A, "Ada")
    monkeypatch.setattr(
        "app.db.dependency.get_database_settings", lambda: get_database_settings(env_file=None)
    )
    with env(DATABASE_URL=pg_server.app_url(db.info.dbname), DB_POOL_MAX_SIZE="2"):
        app = build_app()
        with TestClient(app) as client:  # entering the client runs startup and shutdown
            r = client.get("/api/me", headers=bearer(token_for(A)))
            assert r.status_code == 200 and r.json()["display_name"] == "Ada"
            pool = app.state.db.pool
            assert not pool.closed
    assert pool.closed  # shutdown closed the pool


# ---- 6. rollback and cleanup -----------------------------------------------------------------
def test_error_after_a_write_rolls_the_write_back(make_stack):
    s = make_stack()
    r = s.client.post("/_t/rename-then-fail", headers=bearer(token_for(A)))
    assert r.status_code == 500
    assert profile(s.admin, A)[0] == "Ada"  # not 'Half Done'


def test_database_error_in_a_handler_is_a_generic_500_and_rolls_back(make_stack, caplog):
    s = make_stack()
    with caplog.at_level(logging.DEBUG):
        r = s.client.post("/_t/bad-update", headers=bearer(token_for(A)))
    assert r.status_code == 500
    assert r.json() == {"code": "internal_error", "message": "Internal server error"}
    assert "check" not in r.text.lower() and "profiles" not in r.text
    assert profile(s.admin, A)[0] == "Ada"
    assert "CheckViolation" in caplog.text  # class name logged, not the message


def test_connections_are_returned_and_never_left_in_a_transaction(make_stack):
    s = make_stack(db_pool_max_size=2)
    headers = bearer(token_for(A))
    for _ in range(10):
        s.client.get("/api/me", headers=headers)
        s.client.post("/_t/rename-then-fail", headers=headers)
        s.client.post("/_t/bad-update", headers=headers)
        s.client.get("/api/me", headers=bearer("garbage"))
    stats = s.database.pool.get_stats()
    assert stats["pool_available"] == stats["pool_size"] <= 2
    assert stats["requests_waiting"] == 0
    states = s.admin.execute(
        "select state from pg_stat_activity where usename='app_login' and datname=%s",
        [s.admin.info.dbname],
    ).fetchall()
    assert states and all(st[0] == "idle" for st in states)  # none 'idle in transaction'


def test_pool_survives_more_failures_than_it_has_connections(make_stack):
    s = make_stack(db_pool_max_size=1, db_pool_timeout=2.0)
    for _ in range(12):
        assert (
            s.client.post("/_t/rename-then-fail", headers=bearer(token_for(A))).status_code == 500
        )
    assert s.client.get("/api/me", headers=bearer(token_for(A))).status_code == 200


def test_killed_connections_are_replaced_transparently(make_stack):
    s = make_stack(db_pool_max_size=1)
    assert s.client.get("/api/me", headers=bearer(token_for(A))).status_code == 200
    s.admin.execute(
        "select pg_terminate_backend(pid) from pg_stat_activity where usename='app_login' and datname=%s",
        [s.admin.info.dbname],
    )
    time.sleep(0.3)
    assert s.client.get("/api/me", headers=bearer(token_for(A))).status_code == 200


def test_closing_the_database_closes_the_pool(make_stack):
    s = make_stack()
    s.database.close()
    assert s.database.pool.closed
    r = s.client.get("/api/me", headers=bearer(token_for(A)))
    assert r.status_code == 503  # a closed pool fails closed, not open


# ---- 7. claims cannot leak between pooled connections ----------------------------------------
def raw_state(database: Database):
    with database.pool.connection() as conn:
        return conn.execute(
            "select current_user, session_user, current_setting('request.jwt.claims', true),"
            " current_setting('statement_timeout')"
        ).fetchone()


def assert_clean(row):
    current, session, claims, timeout = row
    assert current == session == "app_login"  # role reset; the pool user is not `authenticated`
    assert claims in (None, "")
    assert timeout == "0"


def test_claims_and_role_do_not_survive_the_request(make_stack):
    s = make_stack(db_pool_min_size=1, db_pool_max_size=1)  # one connection: guaranteed reuse
    r = s.client.get("/_t/whoami", headers=bearer(token_for(A)))
    body = r.json()
    assert body["current_user"] == "authenticated" and body["session_user"] == "app_login"
    assert body["uid"] == str(A) and body["claims"]["sub"] == str(A)
    assert_clean(raw_state(s.database))


def test_claims_do_not_survive_a_failed_request(make_stack):
    s = make_stack(db_pool_min_size=1, db_pool_max_size=1)
    s.client.post("/_t/rename-then-fail", headers=bearer(token_for(A)))
    assert_clean(raw_state(s.database))
    s.client.post("/_t/bad-update", headers=bearer(token_for(A)))
    assert_clean(raw_state(s.database))


def test_next_user_on_the_same_connection_sees_only_their_own_identity(make_stack):
    s = make_stack(db_pool_min_size=1, db_pool_max_size=1)
    seen = []
    for uid in (A, B, A, B, B, A):
        body = s.client.get("/_t/whoami", headers=bearer(token_for(uid))).json()
        seen.append((uid, body["uid"], body["claims"]["sub"]))
    assert all(str(u) == a == c for u, a, c in seen)


def test_hostile_email_cannot_inject_claims(make_stack):
    s = make_stack(db_pool_min_size=1, db_pool_max_size=1)
    evil = f'x@example.com", "sub": "{B}", "role": "service_role'
    body = s.client.get("/_t/whoami", headers=bearer(token_for(A, email=evil))).json()
    assert body["uid"] == str(A) and body["claims"]["sub"] == str(A)
    assert body["claims"]["role"] == "authenticated" and body["current_user"] == "authenticated"
    assert body["claims"]["email"] == evil  # carried as an inert string
    assert_clean(raw_state(s.database))


# ---- 8. concurrent requests stay isolated ----------------------------------------------------
def test_concurrent_requests_from_different_users_stay_isolated(make_stack):
    s = make_stack(db_pool_min_size=1, db_pool_max_size=3, db_pool_timeout=20.0)
    add_user(s.admin, C, "Carol")
    users = {A: "Ada", B: "Bob", C: "Carol"}
    rng = random.Random(7)
    plan = [rng.choice(list(users)) for _ in range(90)]

    async def run():
        transport = httpx.ASGITransport(app=s.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=60) as c:
            calls = []
            for i, uid in enumerate(plan):
                path = "/_t/slow-whoami" if i % 2 else "/api/me"
                calls.append(c.get(path, headers=bearer(token_for(uid))))
            return await asyncio.gather(*calls)

    responses = asyncio.run(run())
    for uid, resp in zip(plan, responses, strict=True):
        assert resp.status_code == 200
        body = resp.json()
        if "uid" in body:
            assert body["uid"] == body["claims"]["sub"] == str(uid)
            assert body["current_user"] == "authenticated"
        else:
            assert body["user_id"] == str(uid) and body["display_name"] == users[uid]
    stats = s.database.pool.get_stats()
    assert stats["pool_available"] == stats["pool_size"] <= 3
    assert stats["requests_waiting"] == 0
    assert_clean(raw_state(s.database))


# ---- 9. health does not depend on the database -----------------------------------------------
def test_health_works_when_the_database_is_unreachable(pg_server, db):
    database = unreachable_database(pg_server, db)
    try:
        client = TestClient(build_app(database), raise_server_exceptions=False)
        for _ in range(3):
            r = client.get("/api/health")
            assert r.status_code == 200 and r.json() == {"status": "ok"}
        assert database.pool.get_stats().get("requests_num", 0) == 0
    finally:
        database.close()


def test_health_works_without_any_database_configuration_and_builds_no_pool():
    with env():
        app = build_app()
        assert TestClient(app).get("/api/health").json() == {"status": "ok"}
    assert getattr(app.state, "db", None) is None


def test_health_works_with_a_malformed_database_url():
    with env(DATABASE_URL="not-a-url", DB_POOL_MAX_SIZE="0"):
        assert TestClient(build_app()).get("/api/health").status_code == 200


# ---- 10. service role is never used by request handling --------------------------------------
def test_requests_run_as_authenticated_never_as_service_role(make_stack):
    s = make_stack()
    body = s.client.get("/_t/whoami", headers=bearer(token_for(A))).json()
    assert body["current_user"] == "authenticated"
    assert body["claims"]["role"] == "authenticated"
    assert body["statement_timeout"] == "5s"


def test_the_pool_login_role_cannot_become_service_role(make_stack):
    s = make_stack()
    assert s.client.get("/_t/escalate", headers=bearer(token_for(A))).json() == {"escalated": False}
    with s.database.pool.connection() as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("set role service_role")


def test_the_pool_login_role_has_no_data_access_outside_a_request_session(make_stack):
    s = make_stack()
    with s.database.pool.connection() as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("select * from public.profiles")
        conn.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("select * from auth.users")


def test_service_role_never_appears_in_application_code():
    offenders = []
    for path in API_APP_DIR.rglob("*.py"):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"""['"]service_role['"]|SERVICE_ROLE""", line):
                offenders.append(f"{path.name}:{n}")
    assert offenders == []


def test_database_session_role_is_a_fixed_constant():
    from app.db import pool

    assert pool.AUTHENTICATED_ROLE == "authenticated"
