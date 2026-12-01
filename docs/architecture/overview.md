# Architecture overview

Authoritative rules: `.kiro/steering/architecture.md`. This page describes what was built.

```
Browser ──► Next.js server (apps/web) ──► FastAPI (services/api) ──► Supabase Postgres (RLS)
   │            Server Components,             │  routers → services → repositories
   │            Server Actions, proxy          ├──► Supabase Storage (private bucket, service key)
   │                                           ├──► Supabase Auth admin API (account deletion only)
   └──► Supabase Auth (sign-in, anon key)      └──► OpenAI (app/imagegen only, optional)
```

- The browser talks only to the Next.js server and to Supabase Auth. It never calls the API or OpenAI and never holds a secret.
- The Next.js server forwards the user's access token to the API (`apps/web/src/lib/api/client.ts`, the only API client).
- The API verifies the token against the project's JWKS and takes the user id from it. It never accepts a user id from the client.
- Each request is one Postgres transaction as the `authenticated` role with the verified claims (public pages: as `anon`, through allowlisted `SECURITY DEFINER` functions). RLS is a second line behind the service-layer checks.

## Modules (`services/api/app/`)

| Module | Owns |
|---|---|
| `auth` | JWT verification (JWKS, ES256/RS256; HS256 legacy opt-in) |
| `db` | Connection pool, per-request role and claims |
| `profiles` | Profile and onboarding, handles, publication, public profile reads |
| `extraction` | Prompt building, paste parsing, schema validation, sensitive and secret filters, imports |
| `review` | Per-source discovery decisions |
| `reconciliation` | Cross-provider comparison: consensus, unique, contradiction |
| `identity` | Canonical identity, history, snapshots, visibility, erase |
| `cards` | Deterministic cards and AI card proposals |
| `imagegen` | The only OpenAI caller, usage limits, private image storage, tombstone maintenance |
| `social` | Follows, connections, blocks, notices, Circles, discovery |
| `privacy` | Allowlist public serializer, secret detection |
| `account` | Account deletion and the only Supabase Auth admin call |

## Data flow

```
paste ─► extraction (validate, store source_submission + discoveries)
      ─► review (confirm / edit / reject per source)
      ─► reconciliation (n sources ─► groups with decisions)
      ─► identity (user-approved statements, private by default)
      ─► cards, public profile (only public statements, allowlisted)
      ─► social (only published profiles and public statements)
```

## Data and deletion

Every user table references `auth.users(id) on delete cascade`. Deleting the Auth user (the last step of account deletion) removes the profile, extraction data, reconciliation, identity and its history, cards, avatars, AI usage, the public profile and handle, and all social rows. Deleting an avatar row by any path writes a `media_tombstones` row so its private storage object is deleted even if storage is down at that moment.

## Migrations

`database/migrations/0001` to `0013` (no `0004`), plain SQL, re-runnable, applied in filename order. See `database/README.md`.
