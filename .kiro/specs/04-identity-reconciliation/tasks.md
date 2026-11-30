# 04 Tasks

- [ ] 4.1 Hypothesis strategies for identity documents (shared in `tests/property/strategies.py`). Tests: strategies produce schema-valid documents.
- [ ] 4.2 Value compatibility + opposites table. Tests: unit boundaries.
- [ ] 4.3 `reconcile()` pure function. Tests: property suite (order independence, no loss, traceability, idempotence) + fixture unit test.
- [ ] 4.4 Migration `0004_identity_drafts.sql`, repository, rebuild-on-change hook in extraction service. Tests: integration.
- [ ] 4.5 `GET /api/identity/draft`. Tests: integration (owner only, 404 when no submissions, never empty-fabricated).
