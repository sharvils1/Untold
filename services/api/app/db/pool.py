"""Connection pool and request-scoped authenticated sessions (Psycopg 3).

Every authenticated request runs in one transaction that is told, transaction-locally, to
  - switch to the `authenticated` database role (never `service_role`), and
  - carry the verified JWT claims in `request.jwt.claims` (what Supabase's `auth.uid()` reads).

`SET LOCAL` and `set_config(..., true)` end with the transaction, so nothing can leak to the next
borrower of a pooled connection. The transaction commits on success and rolls back on any error.
"""

import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg import sql
from psycopg_pool import ConnectionPool, PoolClosed, PoolTimeout

from app.auth.verifier import AuthUser
from app.config import DatabaseSettings
from app.db.errors import DatabaseUnavailable

log = logging.getLogger("app.db")

# The only database role request handling may assume. A fixed constant: never derived from input.
AUTHENTICATED_ROLE = "authenticated"
# The role for public reads: no table privileges, only the allowlisted public functions.
PUBLIC_ROLE = "anon"

_UNAVAILABLE = (psycopg.OperationalError, PoolTimeout, PoolClosed)


def _claims_for(user: AuthUser) -> str:
    claims: dict[str, object] = {
        "sub": str(user.user_id),
        "role": AUTHENTICATED_ROLE,
        "aud": "authenticated",
    }
    if user.email:
        claims["email"] = user.email
    return json.dumps(claims)


class Database:
    """Owns the pool. Create once per process; connects in the background; close on shutdown."""

    def __init__(self, settings: DatabaseSettings):
        self._statement_timeout_ms = settings.db_statement_timeout_ms
        self._pool = ConnectionPool(
            conninfo=settings.database_url.get_secret_value(),
            min_size=settings.db_pool_min_size,
            max_size=settings.db_pool_max_size,
            timeout=settings.db_pool_timeout,
            open=False,
            check=ConnectionPool.check_connection,  # replace connections the server has dropped
            kwargs={
                "connect_timeout": settings.db_connect_timeout,
                "application_name": "untold-api",
                # Transaction-mode poolers can break automatic prepared statements.
                "prepare_threshold": None,
                "options": "-c idle_in_transaction_session_timeout=30000",
            },
        )
        self._pool.open(wait=False)

    @property
    def pool(self) -> ConnectionPool:
        return self._pool

    def close(self) -> None:
        self._pool.close()

    @contextmanager
    def session(self, user: AuthUser) -> Iterator[psycopg.Connection]:
        """One transaction as `authenticated` with `user`'s verified claims. Commit or roll back."""
        try:
            with self._pool.connection() as conn:
                with conn.transaction():
                    conn.execute(
                        sql.SQL("set local role {}").format(sql.Identifier(AUTHENTICATED_ROLE))
                    )
                    conn.execute(
                        "select set_config('request.jwt.claims', %s, true),"
                        " set_config('statement_timeout', %s, true)",
                        [_claims_for(user), str(self._statement_timeout_ms)],
                    )
                    yield conn
        except _UNAVAILABLE as e:
            # Log the exception class only: messages can echo host, port and user names.
            log.error("database unavailable (%s)", type(e).__name__)
            raise DatabaseUnavailable(type(e).__name__) from None

    @contextmanager
    def public_session(self) -> Iterator[psycopg.Connection]:
        """One read-only transaction as `anon`, with no user claims. Used only for public reads;
        `anon` can execute the allowlisted public functions and nothing else."""
        try:
            with self._pool.connection() as conn:
                with conn.transaction():
                    conn.execute(sql.SQL("set local role {}").format(sql.Identifier(PUBLIC_ROLE)))
                    conn.execute(
                        "select set_config('request.jwt.claims', '', true),"
                        " set_config('statement_timeout', %s, true),"
                        " set_config('transaction_read_only', 'on', true)",
                        [str(self._statement_timeout_ms)],
                    )
                    yield conn
        except _UNAVAILABLE as e:
            log.error("database unavailable (%s)", type(e).__name__)
            raise DatabaseUnavailable(type(e).__name__) from None
