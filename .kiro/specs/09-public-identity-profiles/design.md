# 09 Design

## Data (`database/migrations/0012_public_profiles.sql`)

Migration number 0009 in the earlier draft is taken (cards). The reserved list is seeded inside the
migration so one ordered run builds the whole database; there is no separate seed step to forget.

- `reserved_handles(handle text primary key)`. No privileges for `anon` or `authenticated`.
- `public_profiles`: `user_id` (pk, fk auth.users cascade), `handle` (unique, check
  `^[a-z0-9_]{3,24}$`), `published_at`, `show_display_name`, `show_introduction`, `show_interests`
  (all default false), `avatar_id` (composite fk to `avatars (id, user_id)`, `on delete set null`),
  `revision`, `created_at`, `updated_at`.
- `public_profile_cards(user_id, card_id, position)`: composite fk to `cards (id, user_id)` with
  cascade, unique `(user_id, card_id)` and `(user_id, position)`, position 0 to 5.
- Trigger `public_profiles_guard` (security definer): reserved check, `user_id` immutable, handle
  frozen while published, `revision + 1` and `updated_at` on update.
- RLS: owner-only select, insert (unpublished only), update (column grants), delete.
  `anon` has no grants on any of these tables.
- Functions (all `security definer`, `search_path = ''`):
  - `public_profile_build(user_id, cfg)`: internal, no role may execute it. Selects qualifying data
    by explicit column list. This is the only place that decides what is publishable.
  - `public_profile_view(handle)`: `anon`, `authenticated`, `service_role`. Returns null unless the
    handle is published.
  - `public_profile_preview(cfg)`: `authenticated`. Same builder for `auth.uid()` with proposed choices.
  - `public_profile_avatar(handle)`: `anon`. Storage path and mime of the published avatar only.
- `identity_erase()` replaced (copy of 0011 plus `delete from public_profiles`).

## API (`services/api/app/profiles/`)

| Route | Auth | Purpose |
|---|---|---|
| `GET /api/me/public-profile` | owner | handle, state, saved choices, candidates (cards with blockers, avatars) |
| `PUT /api/me/public-profile/handle` | owner | claim or change (while unpublished) |
| `POST /api/me/public-profile/preview` | owner | exact public body for proposed choices, `preview_hash`, notes |
| `POST /api/me/public-profile/publish` | owner | `{choices, preview_hash, confirm}` |
| `POST /api/me/public-profile/unpublish` | owner | immediate |
| `GET /api/public/profiles/{handle}` | none | public body, ETag |
| `GET /api/public/profiles/{handle}/avatar` | none | image bytes, ETag |

- `handles.py`: pure validation and the reserved set. A test proves the set equals the table.
- `app/privacy/public_profile.py`: the allowlist serializer for the whole body. It copies named
  fields from the builder output; unknown keys are ignored. It reuses `identity.serializer.public_view`
  for attributes, so the attribute rule lives in one place and is applied twice (SQL and Python).
- `Database.public_session()`: one transaction as `anon`, no claims, statement timeout.
- The service module calls only these functions and its own repository. It reads cards and avatars
  through the builder, never through another module's repository.
- Errors use the typed `{code, message, details?}` shape: `invalid_handle`, `reserved_handle`,
  `handle_taken`, `handle_locked`, `handle_required`, `stale_preview`, `confirmation_required`,
  `card_not_publishable`, `avatar_not_publishable`, `nothing_to_publish`, `not_found`.

### Preview hash

`preview_hash = sha256(canonical JSON of the public body without published_at)`. The publish call
rebuilds the body from the submitted choices and compares. What the user confirmed is what ships.

### Why a SQL builder

Cards and attributes must be checked together (a card is hidden if any claim is not publishable).
Doing it in one SQL function means the anonymous role never needs table access, the owner preview and
the public view cannot disagree, and the privacy-critical filter is in the database as defence in
depth. The Python serializer repeats the attribute rule on the way out.

## Web (`apps/web`)

- `/u/[handle]` Server Component, `dynamic = "force-dynamic"`, `generateMetadata` from the body,
  `robots: noindex`. No auth call is needed; the page works signed out.
- `proxy.ts` asks the API before rendering `/u/{handle}` and answers a real HTTP 404 for an unpublished,
  unknown or invalid handle. Reason: the app's root loading boundary makes a Server Component that
  calls `notFound()` stream with status 200 (a soft 404). Found in browser QA. It sends no credentials
  and falls through to the page's own error state if the API cannot be reached.
- `/u/[handle]/avatar` route handler proxies the avatar from the API with `Cache-Control: no-cache`.
- `/app/publish` publish studio: handle, field choices, card and avatar picking, preview, confirm,
  unpublish. Server actions call the typed client.
- `lib/api/public.ts`: unauthenticated fetch helper (never sends a token).
- Cards are drawn by `packages/card-renderer` from the public card (a `toRenderable` adapter fills the
  fields the renderer needs with neutral values). The renderer gains an option so the accessible
  description of a public card does not say "Private identity card".

## Verification limits

Everything is tested on a local PostgreSQL with a Supabase shim and a fake image store. Real Supabase
(roles, Storage, `anon` grants for the pool user) and real OpenAI are not verified here.

## Testing

- Unit: handle validation, reserved parity, serializer allowlist, preview hash stability.
- Property: random raw builder output with extra fields never leaks into the body.
- Integration (real PostgreSQL): the privacy scenarios in the requirements, RLS, `anon` access.
- Web: component and page tests, accessibility roles, 360/768/1280 px browser QA.
