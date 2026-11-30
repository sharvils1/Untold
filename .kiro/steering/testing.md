---
inclusion: fileMatch
fileMatchPattern: "{tests/**,**/*test*.py,**/*.test.ts,**/*.test.tsx,services/api/**}"
---

# UNTOLD: Testing

## Layers
| Layer | Location | Tools |
|---|---|---|
| Unit | `tests/unit` (+ colocated web `*.test.ts`) | pytest, Vitest |
| Property | `tests/property` | Hypothesis (Python) |
| Integration | `tests/integration` | pytest + FastAPI `TestClient`, local Postgres |
| E2E | `tests/e2e` | Playwright; only the identity journey |

## Property-based tests (Hypothesis) are required for
- **Schema validation:** any generated valid identity document validates; any document with a mutated required field or an unknown visibility fails.
- **Reconciliation:** for any set of submissions: (a) every output attribute traces to at least one input; (b) no input attribute is silently dropped (it appears as consensus, unique, or contradiction); (c) result is independent of submission order; (d) running twice yields the same result.
- **Privacy serializer:** for any identity with random visibilities, the public view contains no attribute whose visibility is not `public`, no evidence, and no rejected attribute.
- **Extraction parser:** arbitrary text never raises an unhandled exception; it returns a result or a typed error.
- **Sensitive category filter:** no output attribute has a category in the forbidden list.

Hypothesis settings: `max_examples=200` in CI, `deadline=None`. Keep the failing-example database (`.hypothesis/`) git-ignored.

## Rules
- Test behavior and contracts, not implementation details.
- External services (OpenAI, Supabase) are faked behind an interface in unit and integration tests. A fake must never be presented as a real call in docs or demos.
- A separate, opt-in smoke test (`pytest -m live`) calls real OpenAI. It is skipped unless `OPENAI_API_KEY` is set. Record its results in `docs/kiro-usage/` as evidence only when it was actually run.
- Every spec task lists its tests; a task is not done until they pass.
- Bug fix = failing test first.

## Commands (once scaffolding exists)
- API: `uv run pytest services/api tests -q`
- Web: `pnpm --filter web test`
- Property only: `uv run pytest tests/property -q`
