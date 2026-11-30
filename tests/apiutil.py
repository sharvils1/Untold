"""Test wiring for API + database integration tests (real PostgreSQL, locally signed JWTs)."""

import json
import uuid
from dataclasses import dataclass
from typing import Annotated

import psycopg
from authutil import ec_key, make_claims, make_verifier, sign
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.config import DatabaseSettings, Settings
from app.db.dependency import get_database
from app.db.pool import Database
from app.main import create_app

KEY = ec_key("ec-1")

CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]

PROPERTY_USERS = {
    uuid.UUID("10000000-0000-4000-8000-000000000001"): "Prop One",
    uuid.UUID("10000000-0000-4000-8000-000000000002"): "Prop Two",
    uuid.UUID("10000000-0000-4000-8000-000000000003"): "Prop Three",
}


def add_user(admin: psycopg.Connection, uid: uuid.UUID, name: str | None) -> None:
    meta = None if name is None else json.dumps({"display_name": name})
    admin.execute(
        "insert into auth.users (id, email, raw_user_meta_data) values (%s, %s, %s::jsonb)",
        [uid, f"{uid}@example.com", meta],
    )


def token_for(uid: uuid.UUID, email: str | None = "user@example.com", **claims) -> str:
    return sign(make_claims(sub=str(uid), email=email, **claims), KEY)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def db_settings(url: str, **overrides) -> DatabaseSettings:
    values = {"db_pool_min_size": 1, "db_pool_max_size": 2, "db_pool_timeout": 3.0} | overrides
    return DatabaseSettings(_env_file=None, database_url=url, **values)


def add_test_routes(app) -> None:
    """Test-only endpoints that expose what a real request session does inside the database."""
    r = APIRouter(prefix="/_t")

    def who(conn) -> dict:
        row = conn.execute(
            "select current_user, session_user, current_setting('request.jwt.claims', true),"
            " auth.uid()::text, current_setting('statement_timeout')"
        ).fetchone()
        return {
            "current_user": row[0], "session_user": row[1], "claims": json.loads(row[2]),
            "uid": row[3], "statement_timeout": row[4],
        }  # fmt: skip

    @r.get("/whoami")
    def whoami(user: CurrentUser, database: Db):
        with database.session(user) as conn:
            return who(conn)

    @r.get("/slow-whoami")
    def slow_whoami(user: CurrentUser, database: Db):
        with database.session(user) as conn:
            conn.execute("select pg_sleep(0.05)")
            return who(conn)

    @r.post("/update-other")
    def update_other(user: CurrentUser, database: Db, target: uuid.UUID):
        with database.session(user) as conn:
            cur = conn.execute(
                "update public.profiles set display_name='Hacked' where user_id=%s", [target]
            )
            return {"rowcount": cur.rowcount}

    @r.post("/update-all")
    def update_all(user: CurrentUser, database: Db):
        with database.session(user) as conn:
            cur = conn.execute("update public.profiles set display_name='Mass'")
            return {"rowcount": cur.rowcount}

    @r.post("/rename")
    def rename(user: CurrentUser, database: Db, name: str):
        with database.session(user) as conn:
            cur = conn.execute(
                "update public.profiles set display_name=%s where user_id = auth.uid()", [name]
            )
            return {"rowcount": cur.rowcount}

    @r.post("/rename-then-fail")
    def rename_then_fail(user: CurrentUser, database: Db):
        with database.session(user) as conn:
            conn.execute(
                "update public.profiles set display_name='Half Done' where user_id = auth.uid()"
            )
            raise RuntimeError("boom after a write")

    @r.post("/bad-update")
    def bad_update(user: CurrentUser, database: Db):
        with database.session(user) as conn:
            conn.execute("update public.profiles set display_name='' where user_id = auth.uid()")

    @r.get("/escalate")
    def escalate(user: CurrentUser, database: Db):
        with database.session(user) as conn:
            try:
                with conn.transaction():  # savepoint, so the failure does not abort the request
                    conn.execute("set local role service_role")
            except psycopg.errors.InsufficientPrivilege:
                return {"escalated": False}
            return {"escalated": True}

    app.include_router(r)


@dataclass
class Stack:
    app: object
    client: TestClient
    database: Database
    admin: psycopg.Connection


def build_app(database: Database | None = None):
    verifier, _, _ = make_verifier(KEY)
    app = create_app(Settings(_env_file=None, app_env="test"))
    app.state.token_verifier = verifier
    if database is not None:
        app.state.db = database
    add_test_routes(app)
    return app
