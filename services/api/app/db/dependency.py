"""FastAPI dependency `get_database`: the process-wide pool, built lazily on first use.

Usage in a protected route (authentication first, so unauthenticated requests never touch the
database; the pool is built only afterwards):

    def route(user: Annotated[AuthUser, Depends(current_user)],
              database: Annotated[Database, Depends(get_database)]):
        with database.session(user) as conn:
            ...

Why the route opens the session itself instead of a `yield` dependency: FastAPI runs sync
dependency setup and teardown in separate worker threads (40 by default). If every worker is
blocked waiting for a pooled connection, the requests that hold connections cannot get a worker to
run their teardown, so the service deadlocks until the pool timeout. Acquiring, using and releasing
the connection inside one handler thread removes that hazard (regression test:
tests/integration/test_me.py::test_concurrent_requests_from_different_users_stay_isolated).
"""

import logging
import threading

from fastapi import Request

from app.config import ConfigError, get_database_settings
from app.db.errors import DatabaseUnavailable
from app.db.pool import Database

log = logging.getLogger("app.db")
_build_lock = threading.Lock()


def get_database(request: Request) -> Database:
    state = request.app.state
    existing = getattr(state, "db", None)
    if existing is not None:
        return existing
    with _build_lock:
        existing = getattr(state, "db", None)
        if existing is not None:
            return existing
        try:
            state.db = Database(get_database_settings())
        except ConfigError as e:
            log.error("database not configured: %s", [name for name, _ in e.problems])  # names only
            raise DatabaseUnavailable("not_configured") from None
        return state.db
