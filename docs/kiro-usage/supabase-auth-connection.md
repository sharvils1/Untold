# Connecting the API to a real Supabase project (authentication)

**Status: NOT connected. The verifier is tested only with locally generated keys.** No production authentication claim is made until the live test below passes against a real project.

## What the API does
`app/auth/dependency.py::current_user` reads `Authorization: Bearer <token>` and verifies it with `app/auth/verifier.py`.

| Check | Source of truth |
|---|---|
| Signature | Public key from the project JWKS, chosen by the token's `kid` |
| Algorithm | Configured allowlist (`ES256` default; `RS256` only if listed). The header `alg` is only compared to that list |
| Issuer | `SUPABASE_JWT_ISSUER` or `<SUPABASE_URL>/auth/v1` |
| Audience | `SUPABASE_JWT_AUDIENCE` (default `authenticated`) |
| Expiry, subject | `exp`, `sub` required; `sub` must be a UUID; 10 s clock leeway |

Failures: invalid or missing token gives 401 `{"code":"unauthenticated"}` with `WWW-Authenticate: Bearer` (identical body for every cause). If verification cannot be established (auth not configured, JWKS unreachable, bad JWKS) the response is 503 `{"code":"auth_unavailable"}`. Nothing falls back to "allow".

JWKS handling: fetched with a 5 s timeout, no redirects, 100 KB cap, `EC` and `RSA` keys only (symmetric JWKS entries are ignored). Cached 600 s. An unknown `kid` triggers at most one refetch per 30 s, which picks up rotated keys without letting callers force a fetch per request.

## Steps to connect
1. In the Supabase dashboard open **Authentication → JWT Signing Keys** and use an asymmetric key (ES256 recommended by Supabase). Projects still on the legacy secret must migrate, or use the explicit legacy mode below.
2. Set in `.env` (never commit): `SUPABASE_URL=https://<project-ref>.supabase.co`. Nothing else is needed for the default mode.
3. Check the key endpoint from a browser or curl: `https://<project-ref>.supabase.co/auth/v1/.well-known/jwks.json` must return `{"keys":[...]}` with `kty: EC` (or `RSA`) and a `kid`. (Path confirmed in Supabase's signing-keys documentation.)
4. Sign in a real test user (for example with the Supabase client or the password grant) and copy the **access token**. Decode its payload and confirm `iss` equals `<SUPABASE_URL>/auth/v1` and `aud` is `authenticated`. If `iss` differs, set `SUPABASE_JWT_ISSUER` to the exact value. (Issuer format is assumed from convention and still unverified here.)
5. Run the opt-in live test:
   ```
   $env:SUPABASE_URL="https://<project-ref>.supabase.co"
   $env:SUPABASE_TEST_ACCESS_TOKEN="<access token>"
   cd services/api
   uv run pytest -m live -q
   ```
   Expect `2 passed`. Record the date, result and algorithm in `task-1.3-evidence.md`. Do not paste the token.
6. Only after step 5 passes may docs describe authentication as verified against Supabase.

## Optional settings
| Variable | Default | Notes |
|---|---|---|
| `SUPABASE_JWT_ALGORITHMS` | `ES256` | Comma list. Only `ES256` and `RS256` are accepted. Use `ES256,RS256` while a project has both key types |
| `SUPABASE_JWKS_URL` | `<issuer>/.well-known/jwks.json` | https only (http for localhost) |
| `SUPABASE_JWT_AUDIENCE` | `authenticated` | |
| `SUPABASE_JWT_ISSUER` | `<SUPABASE_URL>/auth/v1` | |

## Legacy HS256 mode (explicit opt-in)
Set `SUPABASE_AUTH_MODE=hs256` and `SUPABASE_JWT_SECRET` (at least 32 characters). Only HS256 tokens are then accepted, and asymmetric tokens are refused. Supabase documents HS256 as not recommended for production. Having `SUPABASE_JWT_SECRET` set without the mode does nothing.

## Known limits
- Revocation delay: a revoked signing key can stay trusted until the local cache expires (600 s) plus Supabase's own edge cache (documented as 10 minutes). Urgent revocation needs a restart of the API process until a cache-clear hook exists.
- The cache is per process.
- Authorization (RLS, ownership) is not part of this task.
