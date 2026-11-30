# 01 Tasks

- [x] 1.1 Scaffold `services/api` with `uv` (FastAPI, pydantic-settings, pytest, hypothesis, ruff); `GET /api/health`. Tests: health integration test.
- [x] 1.2 Settings with fail-fast validation. Tests: missing var is named, value never printed.
- [x] 1.3 JWT verification dependency; confirm HS256 vs JWKS for the actual Supabase project first. Tests: unit cases + Hypothesis header fuzz.
- [x] 1.4 Migration `0001_profiles.sql` + RLS + signup trigger. Tests: integration against local Postgres (owner-only select). Verified on PostgreSQL 17.6 with a Supabase auth shim; **real Supabase/CLI verification still pending** (see `docs/kiro-usage/task-1.4-evidence.md`).
- [x] 1.5 `GET /api/me` and the database connection layer. Tests: integration (own row only, 401 without token, 503 when the database is down, rollback, pooled-connection isolation). Verified on PostgreSQL 17.6 with a Supabase auth shim and locally signed JWTs; **real Supabase verification still pending** (see `docs/kiro-usage/task-1.5-evidence.md`).
- [x] 1.6 Scaffold `apps/web` (Next.js, TS strict, Tailwind) and `packages/ui` tokens. Tests: build passes. Also delivered: shared primitives, application shell, Haunted Mirror landing, identity-card frame, loading/error/empty states, token contrast tests (see `docs/kiro-usage/task-1.6-evidence.md`).
- [x] 1.7 Supabase client behind an `AuthAdapter`, sign-in/up pages, proxy guard on `/app`, sign-out, session refresh, `GET /api/me` in the web app. Tests: adapter and form unit tests, proxy tests, Playwright E2E against a local Supabase Auth-compatible test double (see `docs/kiro-usage/phase-1-evidence.md`). **Real Supabase Auth verification still pending.**
- [x] 1.9 Migration `0002_profile_onboarding.sql` (`introduction`, `interests`, `onboarded_at`), `GET /api/interests`, `PUT /api/me/profile`, extended `GET /api/me`. Tests: migration integration (owner-only, constraints, column grants), API integration (ownership, forged user id, validation), Hypothesis (never 500).
- [x] 1.10 Onboarding experience (`/app/onboarding`): name, introduction, interests, review, save through a Server Action. Tests: component tests, E2E.
- [x] 1.11 Authenticated home (`/app`): onboarding redirect, loading, error and unauthenticated states. Tests: component + E2E.
- [x] 1.8 Landing page "Enter the mirror" → sign-in. Tests: E2E.
