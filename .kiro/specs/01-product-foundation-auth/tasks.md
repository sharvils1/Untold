# 01 Tasks

- [ ] 1.1 Scaffold `services/api` with `uv` (FastAPI, pydantic-settings, pytest, hypothesis, ruff); `GET /api/health`. Tests: health integration test.
- [ ] 1.2 Settings with fail-fast validation. Tests: missing var is named, value never printed.
- [ ] 1.3 JWT verification dependency; confirm HS256 vs JWKS for the actual Supabase project first. Tests: unit cases + Hypothesis header fuzz.
- [ ] 1.4 Migration `0001_profiles.sql` + RLS + signup trigger. Tests: integration against local Postgres (owner-only select).
- [ ] 1.5 `GET /api/me`. Tests: integration (own row only, 401 without token).
- [ ] 1.6 Scaffold `apps/web` (Next.js, TS strict, Tailwind) and `packages/ui` tokens. Tests: build passes.
- [ ] 1.7 Supabase client, sign-in/up page, middleware guard on `/app`, sign-out. Tests: E2E happy path.
- [ ] 1.8 Landing page "Enter the mirror" → sign-in. Tests: E2E.
