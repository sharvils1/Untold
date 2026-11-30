---
inclusion: always
---

# UNTOLD: Coding Standards

## General
- Smallest change that satisfies the spec task. No speculative abstraction or unrequested features.
- Work from the spec: read `.kiro/specs/<spec>/` before implementing; update `tasks.md` checkboxes only when the task's tests pass.
- Keep modules small and named by domain (`reconciliation`), not by pattern (`manager`, `helper`).
- No secrets, tokens or personal data in code, logs, fixtures or commits.

## Python (services/api)
- Python 3.12, FastAPI, Pydantic v2, `uv` for env and deps, `ruff` for lint and format, `pytest` + `hypothesis`.
- Type hints everywhere; `mypy`-clean for `app/` is a goal, not a blocker.
- Routers are thin: parse, call service, return. Business rules live in services; SQL lives in repositories.
- Use parameterized queries only.
- Do not log request bodies for extraction or identity endpoints (they contain personal data).

## TypeScript (apps/web, packages/*)
- `strict: true`. No `any` without a comment explaining why.
- Server Components by default; Client Components only for interactivity.
- Data fetching goes through one typed API client in `apps/web/src/lib/api`. Components never call `fetch` on the API directly.
- Tailwind utility classes with design tokens from `packages/ui`; no hard-coded colors.
- Lint with ESLint, format with Prettier.

## Git
- Conventional commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`), one logical change per commit.
- `.kiro/` is committed. `.env` never is.
- A task is done when its tests pass and its spec checkbox is updated in the same commit.

## Definition of done
Tests listed in the task pass, lint is clean, no new untested public behavior, privacy rules in `privacy.md` hold, docs updated if behavior changed.
