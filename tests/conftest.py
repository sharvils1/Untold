"""Shared fixtures. Database fixtures use a throwaway PostgreSQL (see tests/dbutil.py).

If no PostgreSQL binaries are found the database tests SKIP, unless REQUIRE_DB_TESTS=1, in which
case they FAIL. A skipped run must never be reported as database-verified.
"""

import os

import dbutil
import pytest
from dbutil import MIGRATIONS, TempPostgres, apply_migration, apply_shim


@pytest.fixture(scope="session")
def pg_server():
    bin_dir = dbutil.find_pg_bin()
    if bin_dir is None:
        msg = "PostgreSQL binaries not found (install PostgreSQL or set PG_BIN)"
        if os.environ.get("REQUIRE_DB_TESTS"):
            pytest.fail(msg)
        pytest.skip(msg)
    server = TempPostgres(bin_dir)
    try:
        server.start()
        yield server
    finally:
        server.stop()


@pytest.fixture(scope="session")
def profiles_template(pg_server):
    """A database with the Supabase shim and migration 0001 applied; cloned per test."""
    name = pg_server.create_database()
    with pg_server.connect(name) as c:
        apply_shim(c)
        for path in sorted(MIGRATIONS.glob("*.sql")):  # every migration, in filename order
            apply_migration(c, path.name)
    return name


@pytest.fixture
def blank_db(pg_server):
    """Fresh database with only the Supabase shim (no migration)."""
    name = pg_server.create_database()
    conn = pg_server.connect(name)
    apply_shim(conn)
    try:
        yield conn
    finally:
        conn.close()
        pg_server.drop_database(name)


@pytest.fixture
def db(pg_server, profiles_template):
    """Fresh database with the migration applied."""
    name = pg_server.create_database(template=profiles_template)
    conn = pg_server.connect(name)
    try:
        yield conn
    finally:
        conn.close()
        pg_server.drop_database(name)


@pytest.fixture(scope="session")
def shared_database(pg_server, shared_db):
    """A one-connection request-session pool (restricted login role) on the shared database."""
    from apiutil import PROPERTY_USERS, add_user, db_settings

    from app.db.pool import Database

    for uid, name in PROPERTY_USERS.items():
        add_user(shared_db, uid, name)
    database = Database(
        db_settings(
            pg_server.app_url(shared_db.info.dbname), db_pool_min_size=1, db_pool_max_size=1
        )
    )
    database.pool.wait(timeout=10)
    try:
        yield database
    finally:
        database.close()


@pytest.fixture(scope="session")
def shared_db(pg_server, profiles_template):
    """One migrated database shared by property tests (they roll back their own changes)."""
    name = pg_server.create_database(template=profiles_template)
    conn = pg_server.connect(name)
    try:
        yield conn
    finally:
        conn.close()
        pg_server.drop_database(name)
