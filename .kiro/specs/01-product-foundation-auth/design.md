# 01 Design

## Components
- `apps/web`: Next.js App Router, Tailwind, `@supabase/ssr` for session cookies. Routes: `/`, `/sign-in`, `/app` (guarded by middleware).
- `services/api/app/auth`: dependency `current_user()` verifying the Supabase JWT. Decision (task 1.3): asymmetric JWKS verification by default (ES256; RS256 only if configured), legacy HS256 only behind `SUPABASE_AUTH_MODE=hs256`. Algorithms come from configuration, never from the token header; failures are closed (401 invalid, 503 unavailable). Returns `AuthUser(user_id, email)`. See `docs/kiro-usage/supabase-auth-connection.md`.
- `services/api/app/config.py`: Pydantic `Settings` reading env; startup validation.
- `packages/ui/src/styles/tokens.css`: Haunted tokens (single source, contrast-tested); shared components in `packages/ui/src`. Consumed by `apps/web` as TypeScript source via `transpilePackages`. Task 1.6 adopted the midnight navy / deep purple / antique gold / burnt orange palette.

## Data (`database/migrations/0001_profiles.sql`)
`profiles(user_id uuid pk references auth.users on delete cascade, display_name text null (1-40 chars, validated), created_at, updated_at)`. RLS: `authenticated` can select its own row and update only `display_name` of its own row; no insert or delete; `anon` has no access; `service_role` is separate and cannot change `user_id` or `created_at`. A SECURITY DEFINER trigger creates the row on `auth.users` insert from the approved metadata field only. `handle` is added by spec 09 (migration 0009). Details: `database/README.md`.

## API
| Method | Path | Auth | Result |
|---|---|---|---|
| GET | `/api/health` | none | `{status:"ok"}` |
| GET | `/api/me` | JWT | own profile `{user_id, display_name, created_at, updated_at}`; 404 if no profile; 503 `database_unavailable` if the database cannot be reached |

Database access (task 1.5): a Psycopg 3 pool; each authenticated request runs in one transaction with `SET LOCAL ROLE authenticated` and transaction-local verified claims, so RLS applies. Never `service_role`. Details in `database/README.md`.

## Error shape
`{code, message, details?}` via a single exception handler.

## Testing
- Unit: `current_user` accepts a valid token, rejects expired, wrong signature, missing `sub`, `alg=none`.
- Property (Hypothesis): arbitrary Authorization header strings never raise an unhandled exception and never authenticate.
- Integration: `/api/me` returns only the caller's row; `/api/health` has no env values in body.
- E2E (Playwright): landing → sign up → `/app` → sign out.

## Phase 1-2 additions (auth in the web app, onboarding)
- **Adapter:** `apps/web/src/lib/auth/types.ts` defines `AuthAdapter` (`signUp`, `signInWithPassword`, `signOut`). `supabase-adapter.ts` implements it with `@supabase/supabase-js` via `@supabase/ssr` cookie sessions. Components receive an adapter and never import Supabase directly, so tests inject a fake and a different provider is a new adapter.
- **Session:** `@supabase/ssr` cookies. `src/proxy.ts` (Next 16 successor of `middleware.ts`) refreshes the session and verifies claims with `getClaims()` (JWKS, no network call per request once keys are cached), redirects `/app/**` to `/sign-in?next=` and `/sign-in|/sign-up` to `/app` when signed in. The proxy is a UX gate. The API remains the security boundary.
- **API calls:** `src/lib/api` is the only code that calls the API. It runs on the server with the user's access token. Browser JavaScript never receives a call path to the API, so no CORS surface exists.
- **Routes:** `/sign-in`, `/sign-up`, `/app` (home or onboarding redirect), `/app/onboarding`, `/app/summon` and `/app/summon/[provider]` (spec 03 task 3.7a).
- **Env (web):** `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_BASE_URL`, in `apps/web/.env.local`. Missing values render a configuration error page naming the variables, never a fake sign-in.
- **Migration `0002_profile_onboarding.sql`:** adds `introduction text` (null or 1-280 chars, single line, same spoofing rules as display names), `interests text[] not null default '{}'` (max 12, distinct, slug format), `onboarded_at timestamptz`. `authenticated` may update `display_name, introduction, interests, onboarded_at` of its own row. The interest catalog lives in the API (`app/profiles/interests.py`), so the catalog can change without a migration; the database enforces shape only. 0001 is unchanged.
- **API additions:** `GET /api/interests` (auth) returns the catalog; `PUT /api/me/profile` replaces the three user fields and sets `onboarded_at` once; `GET /api/me` also returns `introduction`, `interests`, `onboarded_at`. Interests exclude sensitive categories (privacy rule 7).
- **Local test double:** `tests/e2e/fake_supabase_auth.py` implements the subset of the Supabase Auth HTTP API the client uses (signup, password grant, refresh, user, logout, JWKS with ES256) and writes `auth.users` into the throwaway PostgreSQL so the real signup trigger runs. It is a test double, never a verification of Supabase itself.