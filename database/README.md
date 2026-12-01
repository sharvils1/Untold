# Database

Plain SQL migrations in `migrations/`, applied in filename order. Each migration must be safe to run more than once.

| File | Purpose |
|---|---|
| `0001_profiles.sql` | `public.profiles`, signup trigger, RLS, privileges |
| `0003_source_submissions.sql` | `extraction_requests` (issued prompts) and `source_submissions` (one validated pasted chunk each). Owner-only, immutable for users, composite FK ties provider and owner to the issued prompt, trigger keeps chunk totals consistent |
| `0006_extraction_deletion.sql` | owner may `DELETE` their `extraction_requests` row (RLS); cascades hard-delete its submissions and discoveries. No DELETE on the child tables |
| `0007_reconciliation.sql` | `reconciliation_runs` (immutable, versioned), `_groups`, `_members` (ids and numbers only, composite FKs to the owner and to `discoveries`), append-only `_decisions`; unique `(id, user_id)` added to `discoveries`; security-definer trigger purges groups and decisions when a discovery is deleted |
| `0008_canonical_identity.sql` | Canonical identity (spec 05): `identity_profiles` (revision counter and lock), `identity_attributes` (user-confirmed statements, private by default, status follows text), `identity_attribute_sources` (pointers to discoveries, cleared when a discovery is deleted), immutable `identity_revisions`, `identity_attribute_history` and `identity_snapshots`, `identity_erase()`. Adds unique `(id, user_id)` to `reconciliation_decisions`. Requires PostgreSQL 15+ (`ON DELETE SET NULL (column)`) |
| `0005_source_discoveries.sql` | `discoveries`: per-source proposals under review. Insert only as proposed/private; users update only label, value, status; provenance is immutable |
| `0002_profile_onboarding.sql` | `introduction`, `interests` (max 12, slug-shaped, distinct), `onboarded_at`; `authenticated` may update only those and `display_name` on its own row |
| `0009_cards.sql` | `cards` and immutable `card_revisions` (private only); `identity_erase()` also deletes cards |
| `0010_ai_expression.sql` | `card_proposals`, `avatars`, `ai_usage`, private Storage bucket `avatar-drafts` (only where the `storage` schema exists) |
| `0011_ai_usage_protection.sql` | `ai_limits`, atomic usage reservation, `media_tombstones` written on every avatar delete, maintenance functions for the nil user id |
| `0012_public_profiles.sql` | `public_profiles` (handle, publication choices), reserved handles, allowlisted `SECURITY DEFINER` public reads for `anon` |
| `0013_social.sql` | follows, connections, blocks, notifications, Circles with members, requests and bans, social rate limits, discovery |

Apply order is the filename order. There is no `0004`. Full deployment steps, including the login role and its grants: `docs/deployment.md`. Account deletion removes a user's rows through `on delete cascade` from `auth.users`; only `media_tombstones` rows (storage paths, no content) may outlive the account, until the maintenance job confirms the object is gone.

## Design of `profiles`
- `user_id` is the primary key and a foreign key to `auth.users(id)` with `ON DELETE CASCADE`. Ownership never changes (enforced by column privileges and a trigger, including for `service_role`).
- Columns: `user_id`, `display_name` (optional), `created_at`, `updated_at`. `handle` is not here: handle uniqueness and reserved words belong to spec 09 and arrive in migration 0009.
- `display_name`: 1 to 40 characters, no leading or trailing space, no control, invisible, bidirectional-override or non-ASCII space characters. Enforced by a CHECK constraint.
- Signup trigger `on_auth_user_created` reads only `raw_user_meta_data.display_name`. Invalid or missing values become NULL, so signup never fails on user input. `ON CONFLICT DO NOTHING` makes repeated runs harmless.
- RLS is on. `authenticated` can SELECT its own row and UPDATE only `display_name` of its own row. No INSERT or DELETE for users. `anon` has no privileges. `service_role` has full access and bypasses RLS but cannot change `user_id` or `created_at`.
- The trigger function is `SECURITY DEFINER` with an empty `search_path`, and users cannot execute it directly.

## How it was verified
`uv run pytest` runs `tests/integration/test_profiles_migration.py` and `tests/property/test_profiles_db_properties.py` against a throwaway PostgreSQL started from locally installed binaries (`tests/dbutil.py`). Because that is plain PostgreSQL, Supabase's `auth` schema, roles and `auth.uid()` are emulated by `tests/integration/sql/supabase_shim.sql`. **This is not Supabase.** See `docs/kiro-usage/task-1.4-evidence.md` for what that does and does not prove.

If PostgreSQL binaries are not found the database tests skip. Set `REQUIRE_DB_TESTS=1` to make that a failure (use this in CI), and `PG_BIN` to point at a PostgreSQL `bin` directory.

## How the API talks to the database (task 1.5)
`app/db/pool.py` owns a Psycopg 3 connection pool. Each authenticated request opens one transaction that:
1. switches to the `authenticated` database role with `SET LOCAL ROLE`, and
2. sets the verified claims with `set_config('request.jwt.claims', ..., true)` (what `auth.uid()` reads) plus a statement timeout.

Both settings are transaction-local, so they disappear at commit or rollback and cannot reach the next borrower of a pooled connection. The transaction commits on success and rolls back on any error. The API never switches to `service_role` for request handling.

Routes open the session themselves (`with database.session(user) as conn:`) instead of using a `yield` dependency. A sync `yield` dependency deadlocks when concurrent requests outnumber the worker threads and the pool; see `app/db/dependency.py`.

### Login role for `DATABASE_URL`
Use a dedicated restricted role, not `postgres` and not the service-role key:
- it must be able to `SET ROLE authenticated` (`GRANT authenticated TO <role>`),
- it must NOT be a member of `service_role`, and must own nothing and hold no table privileges itself.

Supabase's built-in `authenticator` role is also a member of `service_role`, so it can escalate if application code ever allowed it. The tests use a role shaped like the recommended one (`app_login`, created by the test shim). Creating this role on a real project needs a password and is a manual step; it is deliberately not in a migration.

## Applying to a real Supabase project (not yet done)
1. Install Docker Desktop and the Supabase CLI, then `supabase init` in the repo root.
2. The CLI reads `supabase/migrations/<timestamp>_<name>.sql`. Copy `0001_profiles.sql` there (for example `20260101000000_profiles.sql`) and keep the two copies identical, or generate the copy in a script.
3. `supabase start`, then `supabase db reset` (applies from scratch) and run the same migration again with `supabase migration up` to confirm re-runs.
4. Re-run the checks in the evidence doc against the real stack: signup through Supabase Auth creates a profile, and PostgREST requests with a real user JWT see only that user's row.
5. For a hosted project, use `supabase link` and `supabase db push`, after backing up.

## Public profiles and the `anon` role (spec 09, migration 0012)

Public pages are read through `public.public_profile_view(handle)` and `public.public_profile_avatar(handle)`. Both are `SECURITY DEFINER`, execute-granted to `anon`, `authenticated` and `service_role`, and select an explicit allowlist. `anon` has no privilege on any table.

The API opens public reads with `set local role anon`. **The role in `DATABASE_URL` must therefore be allowed to switch to `anon` as well as `authenticated`** (`grant anon to <login role>;`). This is a manual step on a real project, like creating the login role itself; it is in the test shim (`tests/integration/sql/supabase_shim.sql`) but cannot be in a migration. Without it every public profile read fails (the API answers 503), and nothing private is exposed. Not yet done on a real Supabase project.
