# Deployment guide

Status: **this guide has not been run against a real Supabase project, a real OpenAI key or a real host.** Everything below was checked against the code and against the local stack (throwaway PostgreSQL with a Supabase shim, a Supabase Auth test double, a fake AI provider). Steps that only a real service can confirm are marked **verify live**.

Shape: one Supabase project (Postgres, Auth, Storage), one API process (FastAPI under uvicorn), one Next.js server, one scheduled job. Any host that runs a Python 3.12 process and a Node 20 process works. No host-specific configuration is in the repo.

## 1. Supabase project

1. Create a project. Note the project URL, the anon key and the service role key (Settings, API).
2. Authentication, JWT Signing Keys: use an **asymmetric** key (ES256 is the default the API expects). The API verifies tokens against `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`. Legacy HS256 works only with `SUPABASE_AUTH_MODE=hs256` and `SUPABASE_JWT_SECRET`.
3. Authentication, Providers, Email: decide on "Confirm email". Both paths are implemented (sign-up shows "Check your email" when confirmation is on).
4. Authentication, URL Configuration: set **Site URL** to the web app's public URL and add it to **Redirect URLs** (for the confirmation email link). The app itself uses password sign-in and does not depend on OAuth redirects. **Verify live** that the confirmation link lands on the site.

## 2. Database migrations

Apply every file in `database/migrations/` in filename order, once, on the project (SQL editor, `psql`, or the Supabase CLI). There is no `0004`; the gap is intentional. Each file is written to be re-runnable.

```
0001_profiles.sql            0007_reconciliation.sql      0011_ai_usage_protection.sql
0002_profile_onboarding.sql  0008_canonical_identity.sql  0012_public_profiles.sql
0003_source_submissions.sql  0009_cards.sql               0013_social.sql
0005_source_discoveries.sql  0010_ai_expression.sql
0006_extraction_deletion.sql
```

Back up first if the project already has data. `0008` needs PostgreSQL 15 or later (Supabase projects are).

With `psql`:

```
for f in database/migrations/*.sql; do psql "$ADMIN_URL" -v ON_ERROR_STOP=1 -f "$f"; done
```

`ADMIN_URL` is the project's `postgres` connection string. Use it only for migrations, never for the API.

## 3. The API's database role (manual, required)

The API connects as a restricted login role and switches to `authenticated` (owner requests) or `anon` (public pages) per transaction. It must never be able to become `service_role`. Run once, as `postgres`, with a strong generated password:

```sql
create role untold_api login password '<generate a long random password>' noinherit;
grant authenticated to untold_api;
grant anon to untold_api;
-- untold_api owns nothing and holds no table privileges of its own.
```

Do not use Supabase's `authenticator` role: it is a member of `service_role`. `DATABASE_URL` is then `postgresql://untold_api:<password>@<host>:5432/postgres?sslmode=require`. If you go through the Supabase pooler, use **session mode** or set the URL to the direct host. The pool already disables automatic prepared statements, so transaction mode should work too. **Verify live** with `GET /api/ready` (step 6).

## 4. Storage

Migration `0010` creates the private bucket `avatar-drafts` (10 MB, PNG/JPEG/WebP) when the `storage` schema exists, which it does on Supabase. Check in Storage that the bucket exists and is **not public**. There is no public bucket: published avatars are streamed by the API through `/u/<handle>/avatar` after a visibility check, and no public or signed URL is ever produced.

## 5. API

Environment (backend only, from your host's secret store; see `.env.example` for every optional value):

| Variable | Value |
|---|---|
| `APP_ENV` | `production` (turns off `/api/docs` and `/api/openapi.json`) |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | project URL and anon key |
| `SUPABASE_SERVICE_ROLE_KEY` | service role key. Used only by `app/imagegen/storage.py` (private images) and `app/account/admin.py` (deleting the Auth user when a user deletes their account). Without it, avatars and account deletion report "not available" and everything else works |
| `DATABASE_URL` | the `untold_api` URL from step 3 |
| `OPENAI_API_KEY`, `OPENAI_TEXT_MODEL`, `OPENAI_IMAGE_MODEL` | optional. Blank switches the AI features off; the deterministic cards keep working. Each model is checked with `GET /v1/models` before first use. See `docs/development/ai-operations.md` |

Start command (from `services/api`):

```
uv sync --frozen --no-dev
uv run --no-dev uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --workers 2
```

Health checks: liveness `GET /api/health` (no dependencies), readiness `GET /api/ready` (opens one `authenticated` and one `anon` transaction; 503 with a typed error if the database or the role grants are wrong).

The browser never calls the API. Only the Next.js server does, so the API needs no CORS configuration. It must be reachable from the web server; it can be public, since every route checks the token.

## 6. Web app

Build-time and runtime environment (public values only):

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | anon key |
| `NEXT_PUBLIC_API_BASE_URL` | the API's base URL as seen from the web server, e.g. `https://api.example.com` |
| `NEXT_PUBLIC_DEMO_SEEDED` | optional. `1` only if you ran the demo seed: labels the three fictional people as demo profiles |
| `NEXT_PUBLIC_PLACEHOLDER_AVATARS` | optional. Leave unset on a real deployment (only for the fake-provider local stack) |

```
pnpm install --frozen-lockfile
pnpm --filter web build
pnpm --filter web exec next start -p $PORT
```

`NEXT_PUBLIC_*` values are inlined at build time: rebuild after changing them. Never put the service role key or the OpenAI key here.

## 7. Scheduled job

Run every 10 minutes with the API's environment, and alert on exit code 1:

```
cd services/api && uv run --no-dev python -m app.imagegen.maintenance
```

It deletes stored pictures whose database rows are gone (for example after a deletion while storage was unreachable) and prints counts only.

## 8. Smoke test

```
cd services/api
uv run python ../../tools/demo/smoke.py --api https://<api> --web https://<web> [--handle mira_vale]
```

It is read-only and sends no credentials. It checks liveness, readiness, that private routes answer 401, that API docs are off, that unknown public pages are real 404s, that `/app` redirects anonymous visitors to sign-in and, with `--handle`, that a published page renders with no private fields. On the local stack it passed all checks except "docs are off" (local runs in `APP_ENV=test`; use `--allow-docs` there).

Then by hand: sign up, onboard, paste a reply (`tools/demo/sample_reply.py` makes a synthetic one), publish, open `/u/<handle>` in a private window, delete the account and confirm the page is gone and sign-in fails.

## 9. Demo data (optional)

`tools/demo/seed.py` creates three fictional people through the public API. On a hosted project it needs `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `API_URL` and a `DEMO_PASSWORD` you choose. See `docs/demo/README.md`.

## What is protected, and what is not

- **AI cost:** per-user limits per minute, hour and day, a global daily image ceiling, and a cap on stored avatars per user, all enforced in the database (`public.ai_limits`, `public.ai_usage`). Identity erase keeps the usage counters, so erasing does not hand back the allowance. Account deletion removes them with the account; a new account starts with a fresh allowance, which is why sign-up limits matter (below).
- **AI failure:** provider errors, timeouts, quota and refusals become typed errors with plain messages. The quota is released for calls that never ran. With no key, the Studio shows a plain "not set up on this server" notice instead of the AI controls.
- **Social abuse:** per-user rate limits on follows, connection requests and Circle actions (`public.social_limits`).
- **Not protected:** sign-up is not rate limited by the app (Supabase Auth's own limits apply), there is no CAPTCHA, no per-IP limit, no reporting or moderation queue. Put the API behind your host's request limits.
