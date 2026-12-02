# How Kiro was used

This lists only what was actually used and what evidence exists. "Verified" means observed working. "Configured" means the file exists but its use inside Kiro was not observed or recorded. Last reviewed at the final release candidate (after commit `bca52db`).

| Capability | Status | Evidence |
|---|---|---|
| Kiro IDE | Verified | Development sessions, including the final release audit, ran in the Kiro IDE agent. |
| Spec-driven development | Verified | `.kiro/specs/`: 13 specs (12 at the final release review, plus spec 13, the judge experience, added afterwards and written before its code), each with `requirements.md`, `design.md`, `tasks.md`. Specs were written before code (for example commit `a2be7a6` for spec 10 precedes `96e7a24`). Task checkboxes were ticked only when the task's tests passed. Completion reported by the project MCP server `list_specs` at the release review (before spec 13 existed): 01 11/11, 02 1/5, 03 8/9, 04 8/9, 05 11/11, 06 8/8, 07 12/12, 08 1/3, 09 9/9, 10 9/9, 11 0/7, 12 0/8. Spec 13 has 7 tasks, all ticked after their tests passed. The unticked tasks are listed in `docs/release/final-report.md`. |
| Steering | Verified | 6 files in `.kiro/steering/`. `architecture.md`, `coding-standards.md`, `privacy.md` and `product.md` are loaded into every agent session as workspace rules and were observed in the final session. They decided concrete things in code: allowlist serializers for public views, the OpenAI call living only in `app/imagegen`, deterministic card text, private-by-default columns. `design-system.md` and `testing.md` are present; their automatic loading was not separately checked. |
| MCP (project server) | Verified | `tools/untold-mcp/server.py` (stdio, read-only) exposes `list_specs`, `next_task`, `read_spec`, `check_public_routes`. In the final session Kiro called `list_specs` (task counts above) and `check_public_routes` (no findings) through the server. `smoke_test.py` also starts it with a real MCP client. The workspace file `.kiro/settings/mcp.json` is committed (commit `ea60c1b`). It holds one `uv run` command and an auto-approve list, no secrets. The README of `tools/untold-mcp` has the same snippet. |
| Property-based testing | Verified | Hypothesis, in `tests/property/` (12 modules: auth, settings, request sessions, profiles RLS, onboarding, extraction, reconciliation, identity, cards, proposals, health, the spec task parser). They run in the normal `pytest` suite. |
| Hooks | Configured | 3 hooks in `.kiro/hooks/`: a manual "Next task briefing", a privacy review when `services/api/app/**/*.py` is edited, and a test run when tests or the MCP helper change. Their firing was not recorded in any evidence document, and in the final session edits were made through the shell, which did not trigger them. Do not claim them as used without recording a run. |
| Custom agents | Configured | 4 agents in `.kiro/agents/` (spec-architect, backend-engineer, frontend-engineer, privacy-reviewer), in the Kiro CLI agent format. No recorded run. |
| Kiro Powers | Not used | None installed. |
| Third-party tooling | Used | uv, ruff, pytest, Hypothesis, psycopg, pnpm, Vitest, Testing Library, ESLint, Prettier, Playwright with Microsoft Edge, a local PostgreSQL 17. Supabase and OpenAI are integrated in code but **not verified live** (see the release report). |

## How the workflow shaped the product

- **Specs first.** Each feature started as requirements and a design that named its privacy rules and tests. The implementation commit followed, then a browser QA commit with evidence (`docs/kiro-usage/phase-*-evidence.md`).
- **Steering as guardrails.** The privacy steering made "is there a test proving a private attribute does not appear publicly" a standing question. The public profile and discovery tests check exactly that (`tests/integration/test_public_profiles.py`, `test_social.py`).
- **Tests against a real database.** Integration tests run on a throwaway PostgreSQL with a Supabase shim, so RLS, grants and triggers are exercised, not mocked. Mutation checks on migrations are recorded in `task-1.4-evidence.md` and `task-1.5-evidence.md`.

## Bugs found by tests and browser QA (from the evidence documents)

| Found by | Bug | Where recorded |
|---|---|---|
| Hypothesis property | A lone `{` in prose before the JSON swallowed the whole pasted document | `phase-2-evidence.md` |
| Concurrency integration test | A `yield` database dependency deadlocked the pool under 90 concurrent requests (about 60 `PoolTimeout`s) | `task-1.5-evidence.md` |
| Migration mutation tests | An update policy weakened to `WITH CHECK (true)` was not caught until the tests were rewritten | `task-1.4-evidence.md`, `task-1.5-evidence.md` |
| Integration test | `NOT IN` over a NULL role let a non-member with a pending request approve join requests on a private Circle | `phase-10-evidence.md` |
| New test | A misconfigured AI environment crashed the API | `phase-7-verification.md` |
| Browser QA | Unpublished handles returned a soft 404 (HTTP 200) because of the root loading boundary | `phase-9-evidence.md` |
| Browser QA | Navigation overflowed by 166 px at 768 px | `phase-10-evidence.md` |
| Browser QA | Checkboxes, radios and the file input had no visible focus ring | `phase-7-verification.md` |
| Release smoke test | A malformed handle such as `/u/no-such-handle` (hyphen) still got a soft 404: the proxy only guarded handle-shaped paths | `docs/release/final-report.md` |

## Reproduce

```
cd services/api && uv run pytest -q
pnpm test && pnpm e2e
cd tools/untold-mcp && uv run --python 3.12 python smoke_test.py
```
