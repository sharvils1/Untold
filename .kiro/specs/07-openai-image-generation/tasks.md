# 07 Tasks
- [x] 7.1 Spec 07 rewritten (requirements, design, tasks); provider docs checked; verification document updated. Tests: none (document).
- [x] 7.2 Config (`OPENAI_TEXT_MODEL`, limits), provider interface and OpenAI adapter with model verification, retry and typed errors. Tests: adapter unit tests on a fake HTTP transport; key isolation.
- [x] 7.3 Migration `0010_ai_expression.sql`. Tests: migration integration (RLS, immutability, one selected avatar, erase).
- [x] 7.4 Card proposal validator (grounding, citations, inferred marking). Tests: unit, property.
- [x] 7.5 Proposal service and routes (preview, create, accept, reject), provenance on revisions. Tests: integration (privacy, ownership, stale, edit, no identity change, fallback).
- [x] 7.6 Avatar prompt, photo handling, storage adapter, limits, service and routes. Tests: unit, integration (limits, concurrency, lifecycle, consent, photo not stored, erase).
- [x] 7.7 Web client, copy, Ask the mirror, avatar studio. Tests: component and page tests for every state.
- [x] 7.8 Full regression, evidence document. Not done: visual and keyboard check in a real browser at 360 and 1280 px (see phase-7-evidence.md).
- [x] 7.9 Hardening: migration `0011` (server-controlled usage and limits, tombstones), maintenance job, erase keeps usage. Tests: `test_ai_protection.py` (direct access attempts, concurrency, lifecycle, account deletion).
- [x] 7.10 Credential and configuration failure tests through the real adapter on a fake transport; a misconfigured environment no longer crashes the API. Tests: `test_ai_readiness.py`.
- [x] 7.11 Real-browser QA at 360, 768 and 1280 px (Edge, signed in, fake provider). Tests: `tests/e2e/ai-studio.spec.ts`; focus rings fixed.
- [x] 7.12 Spec 08 reconciled with spec 07 (one avatar pipeline).
## Open (not part of this spec)
- **Blocker: the user-facing account-deletion flow (spec 11).** Until it exists nothing calls the Supabase Auth admin delete and no `DELETE /api/me` exists. The database side and the media tombstones are ready and tested.
- A live smoke test (`pytest -m live`) against real OpenAI: needs `OPENAI_API_KEY`.
- Real Supabase Storage verification of `SupabaseImageStore` and migration 0010.
- Scheduling `python -m app.imagegen.maintenance` in the real deployment.
- Public avatars and shared cards: specs 09 and 11.
