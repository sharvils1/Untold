# 05 Tasks

- [x] 5.0 First slice: per-source `discoveries`, confirm/edit/reject with provenance, review screen `/app/review/[extractionId]`. Tests: integration (ownership, transitions), property, component, E2E.
- [x] 5.1 Spec 05 rewritten as the canonical identity engine (requirements, design, tasks) and self-reviewed against spec 04 and the privacy rules. Tests: none (document).
- [x] 5.2 Migration `0008_canonical_identity.sql`: profiles, attributes, sources, revisions, history, snapshots, erase function, triggers, RLS. Tests: migration integration (RLS, cross-user, composite FK, immutables, triggers, snapshot and history immutability, erase, account cascade).
- [x] 5.3 Pure rules: `identity/rules.py` (drafts from a decision, status, support state), `identity/snapshot.py` (canonical content, hash), `identity/serializer.py` (public allowlist). Tests: unit + property (determinism, permutation, no forbidden keys).
- [x] 5.4 `reconciliation.service.promotion_source` (read-only) and identity repository and service: promotion, authoring, edit, visibility, remove, restore, history, revisions, erase. Tests: integration (eligibility, evidence integrity, rejected and deleted sources, stale and concurrent writes).
- [x] 5.5 Snapshot service and public preview. Tests: integration (determinism, unchanged, stale revision, immutability via API, privacy).
- [x] 5.6 Routes and schemas under `/api/identity`. Tests: integration (auth, 404 cross-user, validation, no body logging).
- [x] 5.7 Property tests for identity invariants over random action sequences on PostgreSQL.
- [x] 5.8 Web identity experience: `/app/identity`, attribute detail, versions, promotion button on reconcile cards, copy. Tests: component tests.
- [x] 5.9 Playwright journey (promote, evidence, edit, author, public with confirmation, remove, restore, snapshot, history) and the full regression run.
- [x] 5.10 Evidence document `docs/kiro-usage/phase-5-evidence.md`, README and cross-references.

## Open (not part of this spec)
- Task 4.9 and spec 03 task 3.6: real multi-provider verification. Everything here is verified on test-authored data only.
- Real Supabase verification of migration 0008 (local PostgreSQL 17 with a Supabase shim only).
- Spec 09/11: serving public data to other users, connection visibility, export and account deletion flow, XP hooks (spec 12).
