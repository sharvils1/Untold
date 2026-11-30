# Phase 7 verification and hardening (spec 07)

All results below are from runs made after the last code change (commit `0c97511`). The earlier run at `51a89b8` (1064 passed) and the earlier partial fixes are not counted.

## Fresh full-suite results
| Check | Command | Result |
|---|---|---|
| Backend | `REQUIRE_DB_TESTS=1 uv run pytest -q -rs` in `services/api` | **1108 passed, 5 skipped, 0 failed** (10m22s). The 5 skips are the opt-in live tests: 3 OpenAI, 2 Supabase. No database test was skipped. |
| Ruff | `ruff check app ../../tests`, `ruff format --check` | clean, 140 files formatted |
| Web | `pnpm -r test` | web 240 passed, 1 skipped (pre-existing); ui 44 passed; card-renderer 36 passed |
| TypeScript | `pnpm -r typecheck` | clean |
| ESLint | `pnpm -r lint` | clean |
| Production build | `pnpm --filter web build` | succeeded; routes include `/app/studio/avatars` and `/app/studio/avatars/[avatarId]/image` |
| Browser (Edge) | `pnpm exec playwright test tests/e2e` | **25 passed** (6.8m), including the 2 new AI tests |

Two intermediate full runs found real failures that were then fixed: two stale `delete_prefix` expectations and the existing "service role never appears in application code" test, which caught an uppercase variable name in a new docstring. The final run is the one above.

## What changed in this hardening milestone
| Commit | Change |
|---|---|
| `f0866db` | Migration 0011, server-controlled usage limits, tombstones, maintenance job. |
| `5a0f188` | A misconfigured AI environment no longer crashes the API (found by a new test). Credential-failure tests. |
| `2beb624` | Visible focus ring on studio checkboxes, radios and the file input (found by the browser QA). |
| `0a364b9` | Real-browser QA spec, fake-provider steering, screenshots. |
| `0c97511` | Test fixes, spec 07 and 08 reconciliation, operations and evidence docs. |

## Account deletion
**Blocker: there is no user-facing account-deletion flow** (spec 11). No `DELETE /api/me` exists, and nothing calls the Supabase Auth admin delete. Identity erase is not account deletion and is not presented as such.

What exists and is tested (`test_ai_protection.py`, `test_ai_migration.py`, `test_cards_migration.py`, `test_identity_migration.py`):
- Deleting an account by any means cascades the user's cards, card revisions, proposals, avatar rows and usage rows, and the earlier identity tables.
- Every deleted avatar row with a stored picture leaves a tombstone. The tombstone survives the account (no foreign key) and users cannot read it.
- `python -m app.imagegen.maintenance` deletes the objects of left-over tombstones, acknowledges them, counts failures, never hides one (exit 1 while any remains), and is safe to repeat. Tested for an account deleted while the store is up, while the store fails and then recovers, and for a direct row delete that bypasses the API.
- API avatar delete and identity erase delete the object first and clear the tombstone afterwards. If the store fails, the row (or the whole erase) stays and the call is safe to retry.
- Retention: usage rows are kept through an identity erase (they back the limits) and are deleted with the account. They hold no content.
- Not done: scheduling the maintenance job, and the user-facing flow. Both are in `docs/development/ai-operations.md` and the spec 07 task list.

## Usage-limit security
Before: `ai_usage` could be inserted, updated and deleted by its owner through the data API, so a user could erase or release their own usage and reset any limit.

After (migration 0011):
- `authenticated` can only `SELECT` own rows, without the finish token. Insert, update, delete and truncate are refused (tested).
- Reservations go through `ai_usage_reserve`, which reads `public.ai_limits` (service-role-only to change) and uses the lower of the table and the caller. A caller asking for 1000 a minute still gets 3 (tested). The environment can only tighten.
- A reservation is finished once, with a secret token, by its owner. Wrong, guessed, reused or foreign tokens change nothing (tested).
- Identity erase no longer resets the allowance (tested at database and API level).
- The global ceiling counts all users inside the function (tested).
- Concurrency: 16 simultaneous database connections for one user obtained exactly 3 reservations; 8 simultaneous API calls produced at most 3 provider calls (tested).
- Residual risk: the service role (and the database owner) can change `ai_limits` and `ai_usage`, by design. A reservation that is never finished stays counted for the window.

## Real-browser QA (Edge, signed in, FAKE provider and store)
Stack: real Next.js production build, real API, throwaway PostgreSQL with all migrations, Supabase Auth test double. The provider and store are the fakes in `tests/aiutil.py`, steered through `/_t/ai`. **Pictures are generated gradients. No model produced anything.**

Covered at 360, 768 and 1280 px with no horizontal overflow, every control named and at least 40 px tall (32 screenshots in `docs/kiro-usage/screenshots/spec-07-qa/`):
- Expression Studio gallery with the Avatars link.
- AI card wording: choose statements, the exact payload, send by keyboard, pending state with progress, proposals beside the standard wording, edit then keep (new revision with provenance), discard, provider error and retry, unsupported output rejected with an honest message.
- Avatars: empty state, exact prompt preview, pending state with real polling, picture loaded through the authenticated proxy (non-zero natural width), select, photo mode (photo required, consent unchecked and refused, consent given), moderation error then retry, allowance message after repeated starts, delete asks first.
- Keyboard focus ring on every tab stop on the avatars and card pages; `prefers-reduced-motion` leaves no running animation on the studio, avatars and card pages.
- The image URL without a session is not served (not 200). A made-up or malformed picture id is a clean 404.
- A browser bug found and fixed: native checkboxes, radios and the file input had no visible focus ring.
- A note on the screenshots: full-page captures show the sticky site header in the middle of long pages. That is a capture artefact, not a layout bug.

## OpenAI integration readiness
- Model verification stays **pending**. No key exists here and no request to OpenAI was made. The three live tests skipped.
- `test_ai_readiness.py` runs the real adapter on a fake transport: a rejected key (401, 403) gives `provider_rejected`, nothing stored, usage released, no key or provider text in any response, only `GET /v1/models` attempted; a model the key cannot see is listed and then never called (503 `model_unavailable` for wording, a failed avatar for images); an unreachable provider is typed and costs nothing; status never contacts the provider; settings reject a non-https base URL, bad quality, bad size and zero limits by variable name without echoing the value; a broken AI environment switches AI off and the API keeps working (this found and fixed a startup crash).
- Exact steps for live verification: `docs/development/ai-operations.md`, "Live verification".

## Spec reconciliation
Spec 08 is reduced to the items spec 07 does not do (initials avatar and the publish step). The generation pipeline exists once. Spec 08's candidate-set and replace-on-select behaviour and its "attributes inform the avatar" rule were replaced, with the reasons recorded in the spec 08 table.

## Genuine versus simulated
| Item | Genuine | Simulated |
|---|---|---|
| PostgreSQL behaviour, RLS, functions, triggers, cascades | local PostgreSQL with the Supabase shim | not real Supabase |
| Next.js build, API, browser | real (Edge, production build) | Supabase Auth is a test double |
| OpenAI provider | adapter code is real | every response is a fake. No live call was made |
| Supabase Storage | client code is real | every storage response is a fake or in-memory |
| Model quality, image quality, real cost | none | none |
