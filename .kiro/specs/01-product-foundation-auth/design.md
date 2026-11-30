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
