# UNTOLD

Discover yourself. Express yourself. Find your people.

UNTOLD is an identity-first social platform. You ask the AI assistants you already use what they know about you, paste their answers back, compare where they agree and disagree, keep only what you confirm, and turn it into identity cards and a public page that shows exactly what you chose. Then you find people through who they are.

Launch theme: **The Haunted Mirror** (Kiroween). The theme lives in design tokens and copy, not in domain code.

## What works

| Step | What the user does | Where |
|---|---|---|
| Sign up, onboarding | Email and password (Supabase Auth), display name, interests | `/sign-up`, `/app/onboarding` |
| Summon | Copy a personalised extraction prompt for ChatGPT, Claude, Gemini or any JSON-capable assistant. UNTOLD never connects to those accounts | `/app/summon` |
| Import | Paste the reply back (multi-part replies supported). The API validates it against `identity.schema.json`, drops sensitive categories and secrets | `/app/summon/[provider]/import` |
| Review | Confirm, edit or reject each discovery, or delete a whole import | `/app/review` |
| Reconcile | Compare several assistants: consensus, unique observations, genuine contradictions | `/app/reconcile` |
| Identity | Keep, edit, write, remove and restore statements, with history and frozen versions. Everything starts private | `/app/identity` |
| Studio | Deterministic identity cards from your statements. Optional AI wording and AI avatar (OpenAI, backend only, with a preview of exactly what is sent) | `/app/studio` |
| Publish | Claim a handle, choose fields, preview, confirm. Only public statements can appear | `/app/publish`, `/u/[handle]` |
| Social | Discover (with a readable reason for every match), follow, connect, block, notices, Circles with moderation | `/app/discover`, `/app/people`, `/app/circles` |
| Leave | Delete your whole account and everything attached to it. (Identity erase, which keeps the account, exists in the API only: `POST /api/identity/erase`) | `/app/account` |

## Architecture

Modular monolith: one Next.js app, one FastAPI service, one Postgres (Supabase). See [`docs/architecture/overview.md`](docs/architecture/overview.md).

```
apps/web                Next.js 16 (App Router), React 19, Tailwind 4. UI only, no secrets.
services/api            FastAPI, Python 3.12, uv. All business logic, authorization, OpenAI calls.
packages/identity-schema   identity.schema.json (JSON Schema 2020-12), the single source of truth
packages/card-renderer  Deterministic SVG card rendering from structured identity data
packages/ui             Shared React components and design tokens
database/migrations     Plain SQL migrations 0001 to 0013, applied in filename order
tools/demo              Demo seed, synthetic sample reply, production smoke test
tools/untold-mcp        Project MCP server used during development (not a product feature)
.kiro/                  Steering, 13 specs, hooks, custom agents
```

## Run it locally without any accounts

Needs Node 20.9+, pnpm 10, Python 3.12 with [uv](https://docs.astral.sh/uv/), PostgreSQL 15+ binaries on the machine (set `PG_BIN` if they are not found) and Microsoft Edge for the browser tests.

```
pnpm install
cd services/api && uv sync && cd ../..
pnpm e2e                       # full browser regression on a throwaway local stack
```

For a local demo with seeded people, see [`docs/demo/README.md`](docs/demo/README.md). The local stack uses a Supabase Auth test double and a fake AI provider. It is not Supabase and not OpenAI, and the docs say so wherever it matters.

## Configuration

Copy `.env.example` to `.env` (API) and set the three `NEXT_PUBLIC_*` values in `apps/web/.env.local` (web). Never commit either file. Every variable is described in `.env.example`. Real deployment: [`docs/deployment.md`](docs/deployment.md).

## Tests

```
cd services/api && uv run pytest -q          # API, database (real PostgreSQL), property tests
cd services/api && uv run ruff check . ../../tests ../../tools/demo && uv run ruff format --check . ../../tests ../../tools/demo
pnpm typecheck && pnpm lint && pnpm test && pnpm format:check && pnpm build
pnpm e2e                                     # Playwright, Microsoft Edge
```

Latest results: [`docs/release/final-report.md`](docs/release/final-report.md). Release freeze and outstanding external verification: [`docs/release/release-freeze.md`](docs/release/release-freeze.md).

## Project MCP server (optional, development only)

`.kiro/settings/mcp.json` registers a read-only MCP server (`tools/untold-mcp`) that Kiro uses to list specs, show the next task and run a privacy check. It is not part of the product. It needs [`uv`](https://docs.astral.sh/uv/) installed and on the PATH, and the repository root opened as the workspace, because the config uses paths relative to it. Without those, Kiro cannot start the server and everything else still works.

## How it was built

Spec-driven with Kiro: steering documents, one spec per feature (requirements, design, tasks), a project MCP server and property-based tests. An honest account, including what was not used, is in [`docs/kiro-usage/README.md`](docs/kiro-usage/README.md).

## Privacy

Private by default, allowlist serialization for anything another person sees, evidence is owner-only, Postgres RLS behind the API checks, least data to OpenAI, and the user can delete everything. Rules: [`.kiro/steering/privacy.md`](.kiro/steering/privacy.md).

## License

MIT. See [`LICENSE`](LICENSE). Bundled fonts (Fraunces, Inter) are under the SIL Open Font License, see `apps/web/src/fonts/`.
