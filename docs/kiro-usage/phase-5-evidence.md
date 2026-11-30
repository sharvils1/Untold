# Evidence: canonical identity engine (spec 05)

Environment: as in `phase-2-evidence.md`. Base commit `3583fcd`.

## Verification level
| Area | Status |
|---|---|
| Pure rules (promotion drafts, status, support state, snapshots, public view) | Unit and Hypothesis property tests, no database |
| Migration `0008`: RLS, composite foreign keys, triggers, immutability, erase, cascades | Verified on PostgreSQL 17 **with the Supabase auth shim**. Not verified on real Supabase |
| API under `/api/identity` | Integration tests on PostgreSQL 17 with locally signed JWTs |
| Stateful invariants | Hypothesis action sequences against the real service and database |
| Web `/app/identity`, detail, versions, promotion on `/app/reconcile` | Component tests and Playwright (Edge) against the real API and Next.js build, Supabase Auth test double |
| **Every source in every test** | **Test-authored.** No real ChatGPT, Claude or Gemini output is in this repository (spec 03 task 3.6 and spec 04 task 4.9 are open). The tests show the mechanics, not the quality of real cross-provider reconciliation |
| Real Supabase | Not verified |

## What was built
- Spec 05 rewritten first (32 requirements, design, tasks), then self-reviewed before any code. Commit `2b441a2`.
- Migration `0008_canonical_identity.sql` (0001-0007 untouched). Only addition to an older table: a unique `(id, user_id)` on `reconciliation_decisions`.
- `services/api/app/identity/`: `rules.py`, `snapshot.py`, `serializer.py` (pure), `repository.py`, `service.py`, `routes.py`, `schemas.py`. `reconciliation.service.promotion_source` (read only) and `lock_user` are the only reconciliation changes.
- API: `GET /api/identity`, `POST /promotions`, `POST /attributes`, `GET/PATCH /attributes/{id}`, `POST /attributes/{id}/remove|restore`, `GET /revisions`, `GET/POST /snapshots`, `GET /snapshots/{id}`, `GET /public-preview`, `POST /erase`.
- Web: `/app/identity`, `/app/identity/[attributeId]`, `/app/identity/versions`, `/app/identity/versions/[snapshotId]`, an explicit "Add to my identity" step on reconcile cards, a nav link.

## Migration 0008
| Table | Role | Writes by `authenticated` |
|---|---|---|
| `identity_profiles` | revision counter and per-user lock | insert (revision 0), update revision +1 only |
| `identity_attributes` | the user's statements | insert (confirmed, private, version 1 only), update label, value, status, visibility, version |
| `identity_attribute_sources` | pointer to a discovery, role, position | insert only |
| `identity_revisions`, `identity_attribute_history` | one revision per action, per-attribute before and after | insert only |
| `identity_snapshots` | immutable content and SHA-256 | insert only |

Function `identity_erase()` (security definer) is the only way to remove revisions, history or snapshots, apart from deleting the account.

## Identity invariants (all tested)
1. **Nothing is automatic.** Importing, reviewing, reconciling and deciding leave every identity table empty. Entry is only `POST /promotions` (needs `confirm: true`, the current run, the current decision) or `POST /attributes`.
2. **Eligibility.** Only `accept`, `edit`, `keep_multiple` decisions that are the newest for the group, belong to the latest non-stale run, whose sources all still exist and are not rejected, and are not already active in the identity. Everything else is a typed 404, 409 or 422 and writes nothing.
3. **Contradictions are never resolved by the system.** A contradiction can enter only as the claim the user chose, the claims they kept, or their own wording. The unchosen claim is not linked.
4. **Private by default** on promotion, authoring, restore, after removal and after editing public wording. Public needs `confirm_public: true`, an active attribute and a supported or authored one.
5. **Status follows text.** `confirmed` exactly when label and value equal the text at entry, else `edited`. Enforced by a database trigger as well as the service.
6. **Provenance is a pointer, never a copy.** The identity stores no evidence, provider name or quote (asserted by scanning every identity table). Source links cannot change, and cannot point at another user's discovery or decision.
7. **Rejected source:** statement stays, support becomes `source_rejected`, excluded from the public preview, cannot be made public, cannot be promoted (stale run). Confirming the discovery again restores support.
8. **Deleted source:** pointer cleared by the foreign key, evidence gone, attribute stays as `source_deleted`, excluded from the preview. The decision and group are purged by 0007, so it cannot be promoted again.
9. **One action, one revision.** Profile counter, revision rows (1..n, no gaps), and one history row per version of each attribute. A refused action changes nothing (property tested).
10. **Stale-write protection.** Attribute writes carry `expected_version` (409 `stale_attribute`), snapshot saves carry `expected_revision` (409 `stale_identity`). Two concurrent writers with the same version: one 200, one 409. Two concurrent promotions of one decision: one 201, one 409.
11. **Snapshots are deterministic and immutable.** Same statements give identical canonical JSON and hash in any order (property tested). Unchanged content returns the newest snapshot instead of a new version. Updates are refused for `authenticated`, `service_role` and the table owner, and deletes too, except inside erase or account deletion.
12. **Snapshots hold only the user's statements**: no evidence, providers, decision ids or user id (key allowlist asserted).
13. **Public preview is an allowlist** (`id, category, label, value`) of active, public, supported rows. Property test: no private, removed or unsupported row, and no other field, for random inputs.
14. **Owner isolation.** Another user gets 404 on every attribute, snapshot and promotion route, an empty view and preview, and cannot erase anyone else's identity.
15. **Sensitive categories and credentials** are refused in authored and edited text. Identity text is never logged (log capture test).

## Results
| Command | Result |
|---|---|
| `cd services/api && REQUIRE_DB_TESTS=1 uv run pytest -q` | 800 passed, 2 skipped (live Supabase). Previous: 711 passed, 2 skipped |
| New Python tests | migration 25, API 37, unit 15, property 6 (5 pure at 200 examples, 1 stateful at 60 examples of up to 12 actions) |
| `pnpm test` | `apps/web` 157 passed (previous 121), `packages/ui` 44 passed |
| `pnpm e2e` | 23 passed (previous 22). New: `canonical-identity.spec.ts` |
| `pnpm typecheck`, `pnpm lint`, `pnpm format:check`, `ruff check`, `ruff format --check` | clean |

## Design decisions worth knowing
- **The identity holds the user's confirmed statement, not a mirror of the assistant.** Later edits to a discovery do not change it. Deleting an import removes the evidence but not the statement the user confirmed (the statement may be identical to the assistant's wording). The UI says so on the delete screen and marks the statement `source_deleted`. Erase and per-statement removal are the user's tools.
- **Support is computed, not stored**, so rejecting or deleting a source needs no hidden write and no system-authored revision.
- **Public means eligible.** Nothing is served to other users in this spec.
- **Re-adding after removal** is allowed and explicit; the removed row stays in history.

## Known limitations
- No permanent erase of one statement. Removed statements and snapshots keep their text until the whole identity is erased. A per-statement erase would have to rewrite immutable history.
- No revert to a snapshot, no diff view between versions.
- Authored text passes a keyword-based sensitive filter (best effort, false positives possible, same as extraction).
- `connections` visibility exists in the schema, but the API rejects it until spec 10.
- XP hooks (spec 12), export and account deletion flow (spec 11), cards (spec 06) and profiles (spec 09) are not implemented.

## Outstanding verification
- Spec 03 task 3.6 and spec 04 task 4.9: real, scrubbed multi-provider replies. Until then nothing here claims real cross-provider validation.
- Migration `0008` on a real Supabase project (needs PostgreSQL 15+ for `ON DELETE SET NULL (column)`), including RLS through PostgREST and account deletion through Supabase Auth.
