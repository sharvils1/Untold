# Task 1.2 evidence: environment settings and fail-fast validation

Environment: Windows PowerShell, uv 0.12.19, CPython 3.12.14. Commands run from `services/api`.

## Behaviour implemented (`services/api/app/config.py`)
| Scope | Class / loader | When validated | Variables |
|---|---|---|---|
| Core | `Settings` / `get_settings()` | API startup (`create_app()`; also at import of `app.main`) | `APP_ENV` (default development), `LOG_LEVEL` (default INFO) |
| Supabase | `SupabaseSettings` / `get_supabase_settings()` | Only when a Supabase-backed module calls it | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL` required; `SUPABASE_JWT_SECRET` optional |
| OpenAI | `OpenAISettings` / `get_openai_settings()` | Only when the image module calls it | `OPENAI_API_KEY`, `OPENAI_IMAGE_MODEL` required |

- Failures raise `ConfigError` listing variable names and reasons only. The raw pydantic error is not chained (`from None`) because its text includes input values.
- Secrets are `SecretStr`. Blank variables count as unset. `.env` is read from the repo root; process env wins.
- The startup log line prints `app_env` and `log_level` only.

## Commands and results
| Command | Result |
|---|---|
| `uv run ruff format . ../../tests` | Formatted; final `--check`: `14 files already formatted` |
| `uv run ruff check . ../../tests` | Final: `All checks passed!` (one E501 found on the way, fixed) |
| `uv run pytest -q` | First full run: 2 failed, 53 passed (both were duplicate-keyword mistakes in my own tests). Final: **55 passed, 1 warning** |
| `uv run uvicorn app.main:app` with `APP_ENV=bogus-value-xyz` | Exit code 1. Traceback ends with `ConfigError: Invalid application configuration: APP_ENV (Input should be 'development', 'test' or 'production')`. The value is not in the app output. (My first check reported a leak; the only match was the shell echoing my own command line.) |
| `uvicorn app.main:app --port 8767` with no Supabase/OpenAI variables, then `GET /api/health` | `{"status":"ok"}` |

## Tests added (36 new; 55 total)
- Unit `tests/unit/test_settings_validation.py` (22 cases): defaults, valid, empty-as-unset, malformed core values, every missing Supabase and OpenAI variable named, partial sets, malformed URLs, localhost http allowed, password not leaked, secrets masked in `repr`, `.env` parsing, env overrides file.
- Integration `tests/integration/test_startup_config.py` (6): invalid core config fails `create_app()`; health works with no, malformed, and complete credentials; startup log has no secret; a real child interpreter importing `app.main` exits non-zero naming `APP_ENV` and not the value.
- Property (Hypothesis, 200 examples each) `tests/property/test_settings_properties.py` (8): invalid values never appear in errors; loaders raise only `ConfigError`; malformed Supabase values never leak; valid secrets load and stay masked; exactly the missing variables are reported (Supabase and OpenAI).
- Helper `tests/envutil.py` sets a controlled environment; `services/api/pyproject.toml` adds `../../tests` to `pythonpath`.

## Limitations
- Nothing calls the Supabase or OpenAI loaders yet; their wiring happens when those modules are built (tasks 1.3+, spec 07).
- Validation checks format only. It does not test that credentials work, and the OpenAI model name is not checked against `/v1/models` (spec 07, task 7.0).
- `SUPABASE_JWT_SECRET` stays optional until task 1.3 decides HS256 versus JWKS.
- A secret placed in a variable that is not a secret field, or in the process environment shown by a debugger, is outside what these tests cover.
- Starlette `TestClient` deprecation warning for `httpx` is unchanged.
- No push was made. The parent `C:\Users\suyog` repository and `.kiro/settings/mcp.json` were not touched.
