# Task 1.5 evidence: GET /api/me and the database connection layer

Environment: Windows, PowerShell, uv 0.12.19, CPython 3.12.14, FastAPI 0.165.0, psycopg 3.3.9, psycopg-pool 3.3.3, PostgreSQL 17.6 (throwaway instance), PyJWT 2.15.1.

## Verification level
Everything database-related ran on **real PostgreSQL 17.6 with a Supabase auth shim** (`tests/integration/sql/supabase_shim.sql`), using **locally signed JWTs**. It was **not** run on real Supabase, the Supabase CLI, Supabase Auth or Supabase's pooler. The live Supabase tests remain skipped.

## What was built
- `app/db/pool.py`: `Database` owns a Psycopg 3 `ConnectionPool` (health check on checkout, connect timeout, idle-in-transaction timeout, prepared statements disabled). `Database.session(user)` opens one transaction, runs `SET LOCAL ROLE authenticated`, sets `request.jwt.claims` and `statement_timeout` transaction-locally, commits on success and rolls back on any error. Connection failures become `DatabaseUnavailable`.
- `app/db/dependency.py`: `get_database` builds the pool lazily from `DatabaseSettings` on first use.
- `app/config.py`: `DatabaseSettings` and `get_database_settings` (`DATABASE_URL` plus pool and timeout bounds), separate from core settings.
- `app/profiles/` (`routes`, `repository`, `schemas`): `GET /api/me` returns `{user_id, display_name, created_at, updated_at}` for the verified user only; 404 when no profile exists.
- `app/errors.py`: 503 `database_unavailable`; unexpected database errors become a generic 500 and log the exception class only.
- `app/main.py`: a lifespan hook closes the pool at shutdown.

## Defect found by testing, and its fix
My first design used a `yield` dependency to open the session. The concurrency test (90 concurrent requests, pool of 3) produced about 60 `PoolTimeout` responses. Cause: FastAPI runs sync dependency setup and teardown in worker threads (40 by default). With more waiting requests than workers, every worker blocked waiting for a connection, and the requests holding connections could not get a worker to run their teardown: a deadlock until the pool timeout. Fix: routes open the session themselves (`with database.session(user) as conn:`), so acquire, use and release happen in one thread. The same test now passes and remains the regression test. The reason is documented in `app/db/dependency.py`.

## Commands and results
| Command (from `services/api`) | Result |
|---|---|
| `uv add "psycopg[binary,pool]>=3.2"` | psycopg moved from dev to runtime dependencies; psycopg-pool 3.3.3 added |
| `uv run ruff format --check . ../../tests` | `42 files already formatted` |
| `uv run ruff check . ../../tests` | `All checks passed!` |
| `REQUIRE_DB_TESTS=1 uv run pytest -q -rs` | **358 passed, 2 skipped** (the two skips are the opt-in live Supabase tests) |

Test inventory (360 total; 70 new): `test_me.py` 42, `test_database_settings.py` 17, `test_request_session_properties.py` 3 (Hypothesis, 100 examples each), and 8 new `WITH CHECK` and ownership-layer tests in `test_profiles_migration.py` (now 89).

## Coverage against the requested tests
1. Owner retrieves their profile: exact field set, timestamps equal the database values; null display name; 404 when no profile.
2. A cannot retrieve B: `user_id`, `sub`, `id`, `userId` query parameters, `X-User-Id` and cookie headers are ignored; repository returns nothing for another user's id under RLS.
3. A cannot modify B: through a request session an update of B affects 0 rows; unfiltered updates (including `WHERE true`) touch only the caller's row; the owner's write commits.
4. Missing, malformed, wrong scheme, expired and wrong-audience tokens give 401, and the pool receives zero connection requests.
5. Database unavailable: unreachable server gives a 503 `database_unavailable` with no host, port, role or password in the body or logs; an invalid token is still 401; unconfigured `DATABASE_URL` gives 503 naming only the variable; a closed pool fails closed.
6. Rollback and cleanup: an error after a write rolls the write back; a CHECK violation gives a generic 500 and a rollback; after 40 mixed requests every connection is back in the pool and none is "idle in transaction" (checked in `pg_stat_activity`); 12 consecutive failures on a one-connection pool do not exhaust it; killed backend connections are replaced transparently; shutdown closes the pool.
7. No leakage between pooled connections: with a one-connection pool, after success and after failure the next borrower sees the login role, empty claims and the default statement timeout; users alternating on one connection each see only their own identity; a hostile email containing JSON cannot change `sub` or `role`. Hypothesis: any sequence of users and emails never sees another identity and always leaves a clean connection.
8. Concurrency: 90 concurrent requests from 3 users through a 3-connection pool all return the caller's own data, with the pool fully returned afterwards.
9. Health: 200 with an unreachable database (and zero connection requests), with no database configuration (and no pool built), and with a malformed `DATABASE_URL`.
10. Service role: requests run as `authenticated`; the pool login role cannot `SET ROLE service_role` (checked from inside a request and directly) and has no table access outside a request session; no `service_role` string literal exists in application code.

## WITH CHECK regression (from the task 1.4 survivor)
Ownership of a profile is protected by independent layers. Each now has a test that removes the others:
1. Column privileges alone block `user_id` changes (message: permission denied).
2. The BEFORE UPDATE trigger alone blocks them (message: immutable).
3. The update policy's `WITH CHECK` alone blocks them (message: row-level security), including taking over an existing profile id.
4. The SELECT policy applied to the new row is a further layer, but only when the UPDATE reads columns (for example a WHERE clause).

My first version of the `WITH CHECK` test still passed when `WITH CHECK` was weakened, because it used a WHERE clause and layer 4 produced the same error message. The tests now use an unfiltered UPDATE (no column reads) for layer 3, and a separate test documents layer 4. A control test shows an in-scope write still succeeds in the same setup, and another shows that with every other layer removed the open `WITH CHECK` would allow the takeover.

## Mutation checks
Migration (each weakening, `pytest -x`, then restored):

| Mutation | Result |
|---|---|
| update `WITH CHECK (true)` only | **missed at first** (87 passed); **caught** after the rewrite |
| update policy `USING (true)` and `WITH CHECK (true)` | caught |
| ownership trigger disabled | caught |
| `user_id` column made writable | caught |

Database layer (`app/db/pool.py`):

| Mutation | Result |
|---|---|
| no role switch | caught |
| role switch session-wide (`SET ROLE`) | caught |
| claims session-wide (`set_config(..., false)`) | caught |
| role set to `service_role` | caught |
| connection errors not mapped to 503 | caught |
| pool health check removed | caught |
| claims `sub` ignores the verified user | caught |

Two of my mutation runs were inconclusive and were redone: one pattern no longer matched after reformatting, and one multi-line pattern produced a syntax error.

## Other defects in my own tests, found and fixed
- A Hypothesis test used `pytest.skip`, which skipped the whole property after the first matching example; it showed as an unexplained third skip. It now uses `assume`, and running it exposed a NUL-character strategy bug that I fixed.
- `get_stats()` omits zero counters, so the "no connection requested" assertion needed `.get(..., 0)`.
- `random.Random(7)` was re-created per iteration, which would have used one user for all 90 concurrent requests.
- One assertion was vacuous (`... or body["created_at"]`) and one test duplicated a stronger one; both were removed or tightened.

## Limitations
- Not verified on real Supabase. Differences that could matter: Supabase's `authenticator` role is a member of `service_role`, real default grants, Supabase's transaction-mode pooler (prepared statements are disabled as a precaution, untested there), and real `auth.users` behaviour.
- A dedicated restricted login role (member of `authenticated` only) must be created manually on a real project; see `database/README.md`.
- Claims set in the database are built from the verified user id and email, not the full original JWT. Policies that need other claims would require extending `AuthUser`.
- Under sustained overload requests queue for the pool and then receive 503 after `DB_POOL_TIMEOUT`; there is no separate load shedding or `max_waiting`.
- Sync handlers occupy a worker thread while they wait for a connection; the pool size and timeout bound this.
- The `/api/me` 404 uses the generic `not_found` code.
- Starlette `httpx` deprecation warning unchanged.

## Not touched
`.kiro/settings/mcp.json`, the parent `C:\Users\suyog` repository, remotes. Nothing pushed. No Docker or Supabase CLI install. No OpenAI dependency.
