# Authentication and onboarding: development setup

Supabase Auth is the identity provider. The browser signs in with the public anon key and keeps the session in cookies (`@supabase/ssr`). The API never trusts the browser: it verifies the access token itself and takes the user id from the token only. The web app calls the API from the server (Server Components and Server Actions), so the browser never holds a path to the API and no CORS setup is needed.

## What you need

| Value | Where | Secret? |
|---|---|---|
| `SUPABASE_URL` | root `.env` (API) | no |
| `DATABASE_URL` | root `.env` (API), a restricted login role, see `database/README.md` | yes |
| `NEXT_PUBLIC_SUPABASE_URL` | `apps/web/.env.local` | no |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | `apps/web/.env.local` | no (public by design) |
| `NEXT_PUBLIC_API_BASE_URL` | `apps/web/.env.local`, for example `http://localhost:8000` | no |

The service-role key is never read by `apps/web`. If a variable is missing, `/sign-in` and `/sign-up` show a configuration message and `/app` stays closed (redirects to sign-in).

## A. Against a real Supabase project (not yet verified by us)

1. Create a project. Under **Authentication, JWT Signing Keys** use an asymmetric key (ES256). `getClaims()` and the API verifier both rely on the project's JWKS.
2. Apply `database/migrations/0001_profiles.sql` and `0002_profile_onboarding.sql` in order (SQL editor, or `supabase db push` after you install the CLI).
3. Under **Authentication, Providers, Email** decide whether "Confirm email" is on. When it is, sign-up shows "Check your email" and does not sign the user in. Both paths are implemented.
4. Root `.env`: `SUPABASE_URL=https://<ref>.supabase.co` and a `DATABASE_URL` for a restricted login role.
5. `apps/web/.env.local`: the three `NEXT_PUBLIC_*` values (project URL, anon key, API URL).
6. Run the API (`cd services/api && uv run uvicorn app.main:app --port 8000`) and the web app (`pnpm --filter web dev`). Sign up at `http://localhost:3000/sign-up`.
7. Verify the API side with `docs/kiro-usage/supabase-auth-connection.md` (the opt-in `pytest -m live` test).

## B. Fully local, no Supabase account (what the automated tests use)

`pnpm e2e` starts, on 127.0.0.1:

- a throwaway PostgreSQL (needs PostgreSQL binaries, see `tests/dbutil.py`) with a Supabase `auth` shim and all migrations,
- `tests/e2e/fake_supabase_auth.py`, a **test double** of the Supabase Auth HTTP API (port 54421),
- the real UNTOLD API (port 8010),
- the real Next.js production build (port 3010),

then drives Microsoft Edge through the whole journey. To run the stack by hand for manual testing: `cd services/api && uv run python ../../tests/e2e/stack.py`, then start the web app with `NEXT_PUBLIC_SUPABASE_URL=http://127.0.0.1:54421`, `NEXT_PUBLIC_SUPABASE_ANON_KEY=local` and `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8010` set. Emails ending in `@confirm.test` simulate "confirmation required".

This shows that our code works with the real `@supabase/supabase-js` client against the documented API shape. It does **not** show that Supabase itself behaves identically. That stays unverified until section A has been run.

If an interrupted `pnpm e2e` leaves processes on ports 54421, 8010 or 3010, stop them before running again.

## Routes

| Route | Access | Purpose |
|---|---|---|
| `/`, `/sign-in`, `/sign-up` | public (auth pages redirect signed-in users to `/app`) | landing, authentication |
| `/app` | signed in | profile summary, or redirect to onboarding |
| `/app/onboarding` | signed in | name, introduction, interests, review, save |
| `/app/summon` | signed in, onboarded | provider selection |
| `/app/summon/[provider]` | signed in, onboarded | personalised extraction prompt and copy |
| `/app/summon/[provider]/import` | signed in, onboarded | paste the assistant's reply, validation, chunk progress |
| `/app/review` | signed in | the caller's imports with chunk status |
| `/app/review/[extractionId]` | signed in, owner only | stated, inferred, conflicting and unknown discoveries; confirm, edit, reject; provenance |

API: `GET /api/me`, `PUT /api/me/profile`, `GET /api/interests`, `GET /api/extraction/providers`, `GET /api/extraction/prompt?provider=`, `POST /api/extraction/imports`, `GET /api/extraction/imports`, `GET /api/extraction/imports/{extraction_id}`, `PATCH /api/review/discoveries/{id}`.
Apply migrations in filename order: 0001, 0002, 0003, 0005.

## Commands

```
cd services/api && uv run pytest -q          # backend (set REQUIRE_DB_TESTS=1 in CI)
pnpm test                                    # web + ui unit and component tests
pnpm e2e                                     # Playwright journey (needs Edge and PostgreSQL)
```
