# 04 Tasks
- [x] 4.1 Spec 04 rewritten (requirements, design, tasks) and spec 05 cross-reference. Tests: none (document).
- [x] 4.2 `compat.py` + `opposites.py`: normalization, compatibility, negation, opposite sides. Tests: unit boundaries (0.6, negation, pairs).
- [x] 4.3 `engine.py` pure `reconcile()`, fingerprints. Tests: unit fixture + property suite (order independence, idempotence, no loss, traceability, missing never contradicts, verbatim proposals, basis never upgraded).
- [x] 4.4 Migration `0007_reconciliation.sql`. Tests: integration RLS, append-only, composite FK ownership, purge trigger.
- [x] 4.5 Repository, service, `POST /runs`, `GET /latest`. Tests: integration (versioning, unchanged reuse, stale, cross-user, rejected excluded, deleted import cannot reappear).
- [x] 4.6 `POST /groups/{id}/decisions`. Tests: integration (each action, validation, stale run, decision_changed, append-only history, carry-forward, outdated).
- [x] 4.7 Web `/app/reconcile`. Tests: component tests, E2E (keyboard, 360 px).
- [x] 4.8 Evidence document `docs/kiro-usage/phase-4-evidence.md`, README and spec cross-references. Tests: none.
- [ ] 4.9 Real multi-provider verification: reconcile genuine, scrubbed replies from two or more providers. **Open.** Depends on spec 03 task 3.6. Until done, cross-provider reconciliation is verified only on test-authored data.
