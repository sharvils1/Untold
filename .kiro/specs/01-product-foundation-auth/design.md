# 01 Design

## Components
- `apps/web`: Next.js App Router, Tailwind, `@supabase/ssr` for session cookies. Routes: `/`, `/sign-in`, `/app` (guarded by middleware).
- `services/api/app/auth`: dependency `current_user()` verifying the Supabase JWT (HS256 with `SUPABASE_JWT_SECRET`, or JWKS if the project uses asymmetric keys; confirm in task 1). Returns `AuthUser(user_id, email)`.
- `services/api/app/config.py`: Pydantic `Settings` reading env; startup validation.
- `packages/ui/tokens`: initial Haunted tokens from `design-system.md`.

## Data (`database/migrations/0001_profiles.sql`)
`profiles(user_id uuid pk references auth.users, handle text unique null, display_name text null, created_at timestamptz default now())`. RLS: owner can select/update own row. A trigger creates the row on `auth.users` insert.

## API
| Method | Path | Auth | Result |
|---|---|---|---|
| GET | `/api/health` | none | `{status:"ok"}` |
| GET | `/api/me` | JWT | own profile |

## Error shape
`{code, message, details?}` via a single exception handler.

## Testing
- Unit: `current_user` accepts a valid token, rejects expired, wrong signature, missing `sub`, `alg=none`.
- Property (Hypothesis): arbitrary Authorization header strings never raise an unhandled exception and never authenticate.
- Integration: `/api/me` returns only the caller's row; `/api/health` has no env values in body.
- E2E (Playwright): landing → sign up → `/app` → sign out.
