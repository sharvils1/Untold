# Evidence: authentication, onboarding, provider selection, extraction prompt

Environment: Windows, PowerShell, Node 22.18, pnpm 10.15, uv 0.12.19, CPython 3.12, PostgreSQL 17 (throwaway instance), Next.js 16.4.6, `@supabase/supabase-js` 2.x with `@supabase/ssr` 0.12, Playwright 1.65.1 with installed Microsoft Edge.

## Verification level

| Area | Status |
|---|---|
| Our API, database, migrations, web app | Verified by the tests below on a real PostgreSQL 17 |
| `@supabase/supabase-js` and `@supabase/ssr` client code (sign-up, sign-in, sign-out, cookies, `getClaims`) | Exercised for real, but **against a local test double** of the Supabase Auth API |
| Supabase Auth itself, Supabase-hosted JWKS, Supabase RLS roles | **Not verified.** No Supabase project or Supabase CLI was available. The opt-in `pytest -m live` tests stay skipped |
| Response shapes of the test double | Written from the public GoTrue API shape, **not** compared with a live project |

## Delivered

- Spec updates first: 01 (requirements 9-15, design, tasks 1.7-1.11), 02 (source fields, task 2.1), 03 (providers endpoint, prompt contract), 12.
- Identity schema v1.0 (`packages/identity-schema/identity.schema.json`) with 6 valid and 8 invalid fixtures (spec 02 task 2.1).
- Migration `0002_profile_onboarding.sql` (0001 unchanged).
- API: `GET /api/me` (extended), `PUT /api/me/profile`, `GET /api/interests`, `GET /api/extraction/providers`, `GET /api/extraction/prompt`. Typed `ApiError`.
- Web: `/sign-in`, `/sign-up`, `/app`, `/app/onboarding`, `/app/summon`, `/app/summon/[provider]`, `proxy.ts` guard, `AuthAdapter` with Supabase implementation, server-only API client, `PromptCopyBlock`.
- Test double and local stack: `tests/e2e/fake_supabase_auth.py`, `tests/e2e/stack.py`, `playwright.config.ts`.

## Results

| Command | Result |
|---|---|
| `cd services/api && REQUIRE_DB_TESTS=1 uv run pytest -q` | 430 passed, 2 skipped (the live Supabase tests) |
| `pnpm test` | `apps/web` 53 passed, `packages/ui` 44 passed |
| `pnpm e2e` | 11 passed (Edge; real API, real Next.js build, PostgreSQL, Supabase Auth double) |
| `pnpm typecheck`, `pnpm lint`, `pnpm format:check`, `ruff check` | clean |

Baseline before this work: 358 backend, 40 ui, 10 web tests passing.

## Defects found by testing

- Sign-out used `router.replace("/")` followed by `router.refresh()`. The refresh raced the navigation and left the user on a sign-in redirect for the old page. Removing the refresh left a stale signed-in navigation (layouts are not re-rendered on client navigation). Fixed with a full navigation to `/`; the E2E test asserts the signed-out navigation.
- `/app/summon/<unknown>` answers HTTP 200 with the not-found UI, because `loading.tsx` streams the response before `notFound()` runs. The page shows no prompt. Status code accuracy is a known limitation of streamed Next.js routes.
- Clipboard text read back on Windows uses CRLF line endings, so the E2E test normalises them before comparing. The copied text itself is exact.

## Not done, by decision

No Docker, Supabase CLI, remotes or pushes. No OpenAI image generation, no social feed. Pasting provider output (spec 03 tasks 3.1, 3.3-3.7) is the next chapter: the prompt page says so in text and renders no control for it.
