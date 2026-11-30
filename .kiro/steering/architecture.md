---
inclusion: always
---

# UNTOLD: Architecture

Modular monolith. One FastAPI service, one Next.js app, one Postgres. No microservices, no queues unless a spec proves a need.

## Layout

| Path | Role |
|---|---|
| `apps/web` | Next.js (App Router), React, TypeScript, Tailwind. UI only; no secrets, no direct OpenAI calls. |
| `services/api` | FastAPI. All business logic, OpenAI calls, authorization. Python 3.12, managed with `uv`. |
| `packages/identity-schema` | Canonical `identity.schema.json` (JSON Schema 2020-12) plus generated TS types. |
| `packages/card-renderer` | Deterministic card rendering (SVG/React) from structured identity data. |
| `packages/ui` | Shared React components and design tokens. |
| `database/migrations`, `database/seeds` | Plain SQL migrations (Supabase-compatible), ordered by filename. |
| `tools/untold-mcp` | Project MCP server for engineering workflows (not a product feature). |

## API modules (inside `services/api/app/`)

`auth`, `identity` (schema, validation), `extraction`, `reconciliation`, `review`, `cards`, `imagegen`, `profiles`, `social`, `privacy`, `gamification`. Each module owns its router, service, repository and models. Modules call each other only through their service functions, never through another module's repository.

## Key decisions

1. **Schema contract:** `identity.schema.json` is the single source of truth. Pydantic models in the API and TS types in the web app must pass a contract test against it.
2. **Auth:** Supabase Auth issues JWTs. The API verifies them and derives `user_id`. The client never sends a trusted user id.
3. **Authorization:** Enforced in the API service layer and backed by Postgres RLS as defence in depth. Every query is scoped by `user_id` or by an explicit visibility rule.
4. **Cards:** Text, stats and layout are rendered deterministically by `card-renderer`. OpenAI generates only artwork (card backdrop, avatar). The image model never renders identity text.
5. **OpenAI:** Called only from `services/api/app/imagegen`. Key read from env `OPENAI_API_KEY`. The model name comes from config (`OPENAI_IMAGE_MODEL`) and is verified against `GET /v1/models` before use.
6. **Storage:** Supabase Storage. Private bucket for generated drafts; public bucket only for assets the user has published.
7. **Extraction:** The app supplies a structured prompt; the user pastes provider output back. The backend parses and validates it against the schema. It never calls other AI providers.
8. **Errors:** Typed error responses `{code, message, details?}`. No stack traces to clients.

## Data flow

paste → `extraction` (parse, validate, store as `source_submission`) → `reconciliation` (merge n submissions → `identity_draft`) → `review` (user decisions → `identity`) → `cards` / `profiles` (read only user-approved, public-visible fields).

## Environment

Secrets only in `.env` (git-ignored); `.env.example` lists names. Required: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `DATABASE_URL`, `OPENAI_API_KEY`, `OPENAI_IMAGE_MODEL`. `NEXT_PUBLIC_*` variables must never hold secrets.
