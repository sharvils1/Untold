# Task 1.1 evidence: FastAPI backend foundation

All commands run from `services/api` on Windows PowerShell, uv 0.12.19, CPython 3.12.14.

| Command | Result |
|---|---|
| `uv sync --python 3.12` | Installed fastapi, pydantic-settings, uvicorn, pytest, hypothesis, httpx, ruff. Wrote `uv.lock`. |
| `uv run ruff format . ../../tests` | Reformatted files; final run: all files formatted. |
| `uv run ruff check . ../../tests` | First run: 4 import-order errors (fixed with `--fix`). Final run: `All checks passed!` |
| `uv run ruff format --check . ../../tests` | `10 files already formatted` |
| `uv run pytest -q` | `19 passed, 1 warning` (final run, 4.45 s) |
| `uv run uvicorn app.main:app --port 8765` then `GET /api/health` | `{"status":"ok"}` (real server, real HTTP request; process stopped afterwards) |

## Test inventory (19)
- `tests/integration/test_health.py` (7): 200 and body; no auth required; secrets in env not in body or headers; POST gives typed 405; unknown route gives typed 404 with no traceback; docs on outside production; docs off in production.
- `tests/unit/test_config.py` (4): default env, env var read, invalid `APP_ENV` rejected, `.env` read with unrelated keys ignored.
- `tests/property/test_health_properties.py` (2, 200 examples each): arbitrary query params do not change the health response; arbitrary unknown paths always return typed 404.
- Existing spec helper tests (6) still pass; one was changed so it no longer hardcodes task 1.1 as the next task.

## Notes
- Warning: Starlette deprecates `TestClient` over `httpx` in favor of `httpx2`. Harmless now; revisit when upgrading.
- Fail-fast validation of required secrets is task 1.2, not done here. Only `APP_ENV` exists today.
- No remote is configured for this repo; nothing was pushed.
