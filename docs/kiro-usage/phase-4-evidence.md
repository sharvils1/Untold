# Evidence: identity reconciliation (spec 04)
Environment: as in `phase-2-evidence.md`. Base commit `752e15f`.

## Verification level
| Area | Status |
|---|---|
| Engine (grouping, kinds, confidence, ambiguity, fingerprints) | Verified by unit and Hypothesis property tests. Pure function, no database |
| Migration `0007`: RLS, composite foreign keys, append-only, purge trigger | Verified on PostgreSQL 17 **with the Supabase auth shim**. Not verified on real Supabase |
| API (runs, latest, decisions, staleness, isolation, deletion) | Verified by integration tests on PostgreSQL 17 with locally signed JWTs |
| Web `/app/reconcile` | Component tests and Playwright (Edge) against the real API and Next.js build, Supabase Auth test double |
| **Every source reconciled in every test** | **Test-authored.** No real ChatGPT, Claude or Gemini output exists in this repository (spec 03 task 3.6 is still open). This evidence shows the mechanics work. It does **not** show that reconciliation gives good results on real provider output |
| Real Supabase | Not verified |

## What was built
- Spec 04 rewritten first (requirements 1-26, design, tasks 4.1-4.9), spec 05 cross-referenced.
- `services/api/app/reconciliation/`: `compat.py`, `opposites.py`, `engine.py` (pure), `repository.py`, `service.py`, `routes.py`, `schemas.py`.
- Migration `0007_reconciliation.sql` (0001-0006 untouched).
- API: `POST /api/reconciliation/runs`, `GET /api/reconciliation/latest`, `POST /api/reconciliation/groups/{id}/decisions`.
- Web: `/app/reconcile`, `GroupCard`, `ReconcileButton`, link from `/app/review`.

## Migration 0007
- `discoveries`: new `unique (id, user_id)` so other tables can reference a discovery together with its owner (new constraint, 0005 not edited).
- `reconciliation_runs` (immutable, `unique (user_id, version)`), `reconciliation_groups`, `reconciliation_members`: ids, keys, kinds and numbers only. Labels, values and evidence are read from `discoveries` on display.
- `reconciliation_decisions`: append-only, `bigint` identity order, `member_ids` snapshot, shape check per action, `chosen <@ member_ids`.
- Composite foreign keys tie every row to the same owner as its parent and to `discoveries (id, user_id)`.
- `authenticated`: select and insert only on all four tables. No update, no delete.
- Trigger `discoveries_purge_reconciliation` (security definer, `search_path = ''`): deleting a discovery by any path (import delete, account delete) removes the groups containing it and every decision whose `member_ids` include it.

## Reconciliation invariants (all tested)
1. Eligible inputs are discoveries with status `proposed`, `confirmed`, `edited`. `rejected` is excluded; restoring one is an explicit user act that the next run includes.
2. Same input in any order gives the same groups, keys, kinds and fingerprints. Re-running unchanged inputs gives an equal result and, through the API, the same run (200 `unchanged`).
3. Every eligible observation is a claim in exactly one group. Nothing is dropped, duplicated or invented.
4. A proposed value exists only for `agreement` and `unique` and is the verbatim label and value of one claim. Contradictions and variations propose nothing, and a decision on them requires the user's explicit choice.
5. A source that did not mention something never creates or changes a contradiction. It is reported as "not mentioned", and incomplete sources are never blamed for silence.
6. Basis is never upgraded: `explicit` only if all claims are, `inferred` only if all are, otherwise `mixed`. Inferred-only and low-confidence groups are named as such.
7. Contradiction needs a negation of the same statement or opposite sides of a defined pair across two different sources. Different but compatible descriptions are a `variation`.
8. Runs are immutable and versioned per user. A run whose input fingerprint differs from the live one is stale: it shows no groups and accepts no decisions (409 `stale_run`).
9. Decisions are append-only. A request must carry the decision the client last saw (409 `decision_changed` otherwise). A decision applies only to a group with the same fingerprint; if the group changed, the old decision is reported as outdated, not applied.
10. Decisions never change a discovery, a visibility or any identity attribute (no identity table exists yet). Everything stays private.
11. Users are isolated by RLS, composite foreign keys and explicit user filters. Same attribute ids across users do not merge.
12. A deleted import leaves no group, member or decision behind and cannot return in a later run (its id is dead, see spec 03 task 3.8).
13. Nothing from labels, values or evidence is logged (tested with debug logging on).

## Results
| Command | Result |
|---|---|
| `cd services/api && REQUIRE_DB_TESTS=1 uv run pytest -q` | 711 passed, 2 skipped (live Supabase). Previous: 625 |
| of which new: unit 32 + property 10 + migration 18 + API 26 | 86 |
| `pnpm test` | `apps/web` 121 passed, `packages/ui` 44 passed. Previous: 103 and 44 |
| `pnpm e2e` | 22 passed. Previous: 19 |
| `pnpm typecheck`, `pnpm lint`, `pnpm format:check`, `ruff check`, `ruff format --check` | clean |

Property tests run 200 examples each: order independence, idempotence, no loss, traceability, verbatim proposals, kind follows source count, basis never upgraded, a new unrelated source changes no existing group, users never mix, dropping an observation removes only that claim.

## Design decisions worth knowing
- **Sources are extractions, not providers.** A user can import the same provider twice; those agree but are flagged `same_provider_only` and get no independence bonus.
- **Decisions are recorded, not promoted.** The confirmed identity belongs to spec 05. The UI says an accepted value is "not yet part of an identity card".
- **Runs store ids only**, so deleting an import cannot leave readable content behind in an old run.
- **`variation` was added** to spec 04's original three kinds so that two different but compatible descriptions are not presented as a conflict.

## Known limitations
- **No real multi-provider verification.** Task 4.9 is open. Do not describe cross-provider reconciliation as proven until two or more real, scrubbed provider replies have been compared (needs spec 03 task 3.6).
- Matching is lexical (token overlap 0.6, negation, four opposite pairs). It will miss paraphrases that share few words and may merge unrelated items that share an id or label inside a category. Real data will show how well the thresholds hold; the algorithm version string will change if rules change, which makes old decisions "outdated" rather than silently reused.
- A run goes stale on any added, edited, rejected or deleted discovery and must be recomputed by the user (deliberate, no background jobs).
- Verified on the Supabase shim, not on real Supabase.
