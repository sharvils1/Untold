# 01 Product foundation and authentication (P0)

## Goal
A running web + API skeleton where a user can sign up, sign in, sign out, and reach an authenticated area. Everything else builds on this.

## Requirements
1. WHEN a visitor opens `/` THEN the system SHALL show the Haunted Mirror landing with a working "Enter the mirror" action leading to sign-in.
2. WHEN a visitor signs up with email and password (or magic link) via Supabase Auth THEN the system SHALL create an account and a `profiles` row with `user_id`, an optional validated `display_name` (taken only from the approved signup metadata field `display_name`), `created_at` and `updated_at`. (`handle` moved to spec 09's migration so its uniqueness and reserved-word rules are enforced in one place.)
3. WHEN a request reaches a protected API route without a valid Supabase JWT THEN the API SHALL return 401 `{code:"unauthenticated"}`.
4. WHEN a valid JWT is supplied THEN the API SHALL derive `user_id` from the token only and ignore any client-supplied user id.
5. WHEN a signed-in user requests `GET /api/me` THEN the system SHALL return their own profile.
6. WHEN the user signs out THEN the web app SHALL clear the session and redirect to `/`.
7. The system SHALL expose `GET /api/health` returning 200 without auth and without any secret values.
8. The system SHALL load configuration from env and fail fast at startup naming any missing variable (not its value).

9. WHEN a visitor without a session requests any `/app` route THEN the web app SHALL redirect to `/sign-in?next=<path>` (same-origin relative paths only) and SHALL NOT render protected content.
10. WHEN a signed-in user opens `/sign-in` or `/sign-up` THEN the web app SHALL redirect to `/app`.
11. IF sign-up requires email confirmation (no session returned) THEN the UI SHALL say so honestly and SHALL NOT behave as if signed in.
12. WHEN the API is unreachable or rejects the session THEN the `/app` area SHALL show an explicit error or sign-in prompt, never an empty or invented profile.
13. WHEN a signed-in user without `onboarded_at` opens `/app` THEN the web app SHALL send them to `/app/onboarding`.
14. WHEN the user saves onboarding THEN the API SHALL store `display_name` (1-40 chars, required), `introduction` (optional, 1-280 chars, single line), and `interests` (0-12 distinct ids from the server catalog) on the caller's own profile only, and SHALL set `onboarded_at` once. A request carrying a user id or any other field SHALL be rejected (422).
15. The browser SHALL hold only `NEXT_PUBLIC_SUPABASE_URL` and the anon key. The service-role key SHALL never be read by `apps/web`. Calls to the API SHALL be made server-side (Server Components and Server Actions) with the user's access token.
## Acceptance criteria
- Sign up, sign in, sign out work against a real Supabase project (or local Supabase), demonstrated manually and by an E2E test.
- Protected route with no/expired/forged token returns 401.
- `/api/health` and startup failure message contain no secret values.
- No UI control exists for a feature that is not built (no social or settings links yet).
