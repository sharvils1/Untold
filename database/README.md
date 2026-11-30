# Database

Plain SQL migrations in `migrations/`, applied in filename order. Each migration must be safe to run more than once.

| File | Purpose |
|---|---|
| `0001_profiles.sql` | `public.profiles`, signup trigger, RLS, privileges |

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

## Applying to a real Supabase project (not yet done)
1. Install Docker Desktop and the Supabase CLI, then `supabase init` in the repo root.
2. The CLI reads `supabase/migrations/<timestamp>_<name>.sql`. Copy `0001_profiles.sql` there (for example `20260101000000_profiles.sql`) and keep the two copies identical, or generate the copy in a script.
3. `supabase start`, then `supabase db reset` (applies from scratch) and run the same migration again with `supabase migration up` to confirm re-runs.
4. Re-run the checks in the evidence doc against the real stack: signup through Supabase Auth creates a profile, and PostgREST requests with a real user JWT see only that user's row.
5. For a hosted project, use `supabase link` and `supabase db push`, after backing up.
