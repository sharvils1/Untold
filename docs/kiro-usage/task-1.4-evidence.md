# Task 1.4 evidence: profiles migration, RLS and signup trigger

Environment: Windows, PowerShell, uv 0.12.19, CPython 3.12.14, psycopg 3.3.9, PostgreSQL 17.6.

## Phase A: environment discovery (nothing installed or changed)
| Item | Finding |
|---|---|
| Docker | Client 28.3.2 installed. Daemon **not running** (Docker Desktop installed, stopped; its WSL distro stopped) |
| Supabase CLI | **Not installed** (global or repo) |
| Local PostgreSQL | 17.6 installed, service `postgresql-x64-17` running on 5432. No credentials available to me, so it was **not used** |
| Repo database tooling | None: `database/migrations` and `seeds` were empty; no `supabase/` folder, `config.toml`, migration tool or DB driver |
| Machine | 15.7 GB RAM, 161 GB free disk, WSL 2 and hypervisor present, so Supabase local is feasible after installing the CLI and starting Docker Desktop |

## What was verified, and on what
The migration was executed against a **throwaway PostgreSQL 17.6 instance** started from the installed binaries (temp directory, 127.0.0.1, random port, random password in memory, removed afterwards). The installed service was not touched.

Supabase's `auth` schema is emulated by `tests/integration/sql/supabase_shim.sql`: roles `anon`, `authenticated`, `service_role` (bypasses RLS), `auth.users`, `auth.uid()` (same definition as Supabase) and Supabase's default privileges for new public tables. Requests are simulated by `SET LOCAL ROLE` plus the `request.jwt.claims` setting, as PostgREST does.

**This verifies the SQL, RLS policies and privileges on real PostgreSQL. It does not verify behaviour on real Supabase** (real `auth.users` schema and triggers, real default grants, PostgREST, Supabase Auth signup). No claim is made about those.

## Commands and results
| Command (from `services/api`) | Result |
|---|---|
| `uv add --dev "psycopg[binary]>=3.2"` | psycopg 3.3.9 added as a dev dependency |
| `uv run ruff format --check . ../../tests` | `30 files already formatted` |
| `uv run ruff check . ../../tests` | First runs: E501 on long SQL strings in tests (now ignored for the tests folder only) and one import-order fix. Final: `All checks passed!` |
| `REQUIRE_DB_TESTS=1 uv run pytest -q` | **288 passed, 2 skipped** (the 2 skipped are the opt-in live Supabase auth tests) |

Database tests: 81 integration (`test_profiles_migration.py`) and 4 Hypothesis properties at 200 examples each (`test_profiles_db_properties.py`).

## Coverage against the requirements
- Fresh migration: columns, nullability, primary key, foreign key with cascade, RLS enabled, exact policy set (`profiles_select_own`, `profiles_update_own`, role `authenticated` only).
- Repeat migration: applied 3 times with no error; one trigger on `auth.users`, one on `profiles`, two policies; user data and edits preserved; users that existed before the migration are backfilled once.
- Signup creates a profile; 20 metadata shapes (valid, trimmed, unicode, too long, empty, control, zero-width, bidi override, no-break space, wrong JSON types, null, array, string) never fail signup and only a valid name is kept; hostile keys (`user_id`, `created_at`, `role`, `is_admin`, `full_name`, `name`) and app metadata are ignored.
- Duplicate trigger invocation (a second trigger calling the same function) and replaying the function on update: one profile, existing name never overwritten.
- Constraint: 12 invalid names rejected by the database, 7 valid accepted; profile needs an existing auth user; deleting the auth user deletes the profile.
- Owner: reads only own row; updates `display_name` and `updated_at` advances; can clear the name; invalid name rejected.
- Isolation: user A cannot read, update, or take over user B's profile; unfiltered `UPDATE`, `WHERE true` and `WHERE 1=1` touch only the caller's row; no JWT subject or unknown subject sees nothing.
- Privileged fields: `user_id`, `created_at`, `updated_at` cannot be updated by users (permission denied); users cannot insert, delete, or read `auth.users`; `handle_new_user()` is not executable by `anon` or `authenticated` and is `SECURITY DEFINER` with an empty `search_path`.
- Anonymous: select, count, update, insert and delete denied, also with a forged subject claim.
- Service role: can read and update all profiles, cannot change `user_id` or `created_at`, cannot bypass the display-name constraint.
- Properties against the real database: for any text the extracted name is null or valid; signup never fails and never stores an invalid name; arbitrary JSON metadata shapes never break signup; an owner update stores a value only if the database accepts it.

## Mutation check (can the tests fail?)
Each line is one deliberate weakening of `0001_profiles.sql`, run with `pytest -x`, then restored (final file identical to the original).

| Mutation | Result |
|---|---|
| user may update every column | caught |
| select policy `using (true)` | caught |
| update policy `using (true)` | **missed at first** (78 passed) |
| RLS not enabled | caught |
| anon granted select | caught |
| default grants not revoked | caught |
| display-name CHECK removed | caught |
| trigger without `ON CONFLICT DO NOTHING` | caught |
| trigger reads a different metadata key | caught |
| ownership immutability trigger disabled | caught |
| signup function executable by users | caught |
| user granted insert | caught |
| update policy `using (true)` again, after adding unfiltered-UPDATE tests | **caught** |
| update policy `WITH CHECK (true)` only | **not caught** (see limitations) |

The survivor taught us something: PostgreSQL applies SELECT policies to an UPDATE only when its WHERE clause reads columns, so the select policy was masking the open update policy. Tests for `UPDATE` without a column filter were added.

## Skip behaviour (so a skipped run is never read as verified)
With PostgreSQL binaries undiscoverable: 81 skipped with the reason shown. With `REQUIRE_DB_TESTS=1`: the same run fails. Use `REQUIRE_DB_TESTS=1` in CI.

## Limitations
- Not run on real Supabase or the Supabase CLI: Docker Desktop is stopped and the CLI is not installed. Pending steps are in `database/README.md`.
- The shim is an approximation. Differences that could matter: real default privileges and grants, extra roles such as `supabase_auth_admin`, the real `auth.users` columns and triggers, and PostgREST's role switching.
- The `WITH CHECK` clause of the update policy is defence in depth that users cannot reach today: column privileges and the immutability trigger already prevent ownership changes. A mutation that only weakens it is not caught.
- `handle_new_user()` does not swallow errors, so a database fault would fail signup visibly instead of creating a user without a profile.
- Table owner (and superuser) bypasses RLS by design; `FORCE ROW LEVEL SECURITY` is not used because the SECURITY DEFINER trigger runs as the owner.
- Hypothesis excludes NUL characters because PostgreSQL text and jsonb cannot store them.
- Test databases use `--no-locale` (C locale); the character-class check uses explicit Unicode ranges so it does not depend on locale.

## Not touched
`.kiro/settings/mcp.json`, the parent `C:\Users\suyog` repository and its remote, the installed PostgreSQL service. No Git remote was configured and nothing was pushed.
