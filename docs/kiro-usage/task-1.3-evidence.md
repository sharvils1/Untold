# Task 1.3 evidence: JWT verification dependency

Environment: Windows PowerShell, uv 0.12.19, CPython 3.12.14, PyJWT 2.15.1 with `cryptography`. Commands run from `services/api`.

## Verified claim
The verifier and the `current_user` dependency behave correctly against **locally generated keys and tokens**. It has **not** been run against a real Supabase project (see `supabase-auth-connection.md`). The two live tests are skipped.

## Commands and results
| Command | Result |
|---|---|
| `uv add "pyjwt[crypto]>=2.9" "httpx>=0.27"` | Installed pyjwt 2.15.1, cryptography 50.0.2. `httpx` moved from dev to runtime dependencies |
| `uv run ruff format . ../../tests` | Final: `26 files left unchanged` |
| `uv run ruff check . ../../tests` | First run: 8 findings (7 auto-fixed import order; 1 B008 on `Depends` default in a test, fixed with `Annotated`). Final: `All checks passed!` |
| `uv run pytest -q` | **203 passed, 2 skipped, 1 warning** |
| `uv run pytest -q -m live -rs` | `2 skipped, 203 deselected`; reason: `set SUPABASE_URL and SUPABASE_TEST_ACCESS_TOKEN` |

## Mutation check (are the tests able to fail?)
Auth test files only (87 tests); each line is one deliberate weakening of `verifier.py`, restored byte-for-byte afterwards:

| Mutation | Result |
|---|---|
| none (baseline) | 87 passed |
| signature verification off | 20 failed |
| algorithm allowlist off | 8 failed |
| audience check off | 14 failed |
| issuer check off | 3 failed |
| key/algorithm match off | 3 failed |
| required claims off | 2 failed |

My first mutation run was invalid: passing explicit file paths made pytest skip `services/api/pyproject.toml`, so all three files failed to import (`3 errors`). It was rerun with `-c pyproject.toml` and a baseline.

## What the 150 new tests cover
- Unit, verifier (54): valid ES256 and RS256; RS256 refused unless configured; expired, not-yet-valid, each missing required claim, wrong issuer and audience, non-UUID subject; tampered payload and signature; wrong key with a known `kid`; `none` in four casings; HS256 algorithm confusion using the public key as secret; ES256 header against an RSA or P-384 key; 1024-bit RSA; missing `kid`; embedded `jwk` and `jku` headers ignored; malformed tokens; legacy HS256 mode; constructor misuse; no token text in errors.
- Unit, JWKS (36): caching and TTL; rotation, unknown `kid`, refetch interval; revoked key dropped; invalid, empty, non-JSON and symmetric JWKS; bad entry isolated; failed fetches rate limited and recoverable; empty refresh keeps good cache; `http_fetch` status, redirect, size cap and network errors.
- Unit, settings (25): defaults and derived URLs; overrides; algorithm allowlist; HS256 mode and secret rules; https requirement; secrets masked; core startup unaffected.
- Integration (22): 200 for valid token; client-supplied user ids ignored; 401 for each missing or malformed header form; identical 401 bodies for different failure causes; 503 on JWKS outage and on missing configuration; health works without auth config; lazy verifier built once from env; HS256 only with explicit mode; tokens never in responses or logs.
- Property, Hypothesis 200 examples each (11): arbitrary text and dotted or base64 garbage never authenticates and only raises `AuthError`; any forged subject with the original signature is rejected; any single-character signature change is rejected; expiry boundary; any other issuer or audience is rejected; JWKS fetch count never exceeds one per refetch window for any lookup pattern; a known key keeps working while unknown ids are probed.
- Live (2, skipped): real token verifies against the real JWKS; tampered real token is rejected.

## Limitations
- No real Supabase integration test has been run, so authentication is **not** claimed verified.
- Issuer format (`<SUPABASE_URL>/auth/v1`) is assumed; confirm from a real token (step 4 in the connection guide).
- Revocation can lag by up to the cache TTL plus Supabase's edge cache.
- The verifier cache is per process; there is no cache-clear endpoint.
- `/api/me` and profile creation are tasks 1.4 and 1.5; no protected route exists in the app yet (tests add a test-only route).
- Starlette `httpx` deprecation warning unchanged.

## Not touched
`.kiro/settings/mcp.json`, the parent `C:\Users\suyog` repository, remotes. Nothing pushed.
