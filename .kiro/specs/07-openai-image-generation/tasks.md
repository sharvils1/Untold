# 07 Tasks
- [x] 7.1 Spec 07 rewritten (requirements, design, tasks); provider docs checked; verification document updated. Tests: none (document).
- [x] 7.2 Config (`OPENAI_TEXT_MODEL`, limits), provider interface and OpenAI adapter with model verification, retry and typed errors. Tests: adapter unit tests on a fake HTTP transport; key isolation.
- [x] 7.3 Migration `0010_ai_expression.sql`. Tests: migration integration (RLS, immutability, one selected avatar, erase).
- [x] 7.4 Card proposal validator (grounding, citations, inferred marking). Tests: unit, property.
- [x] 7.5 Proposal service and routes (preview, create, accept, reject), provenance on revisions. Tests: integration (privacy, ownership, stale, edit, no identity change, fallback).
- [x] 7.6 Avatar prompt, photo handling, storage adapter, limits, service and routes. Tests: unit, integration (limits, concurrency, lifecycle, consent, photo not stored, erase).
- [x] 7.7 Web client, copy, Ask the mirror, avatar studio. Tests: component and page tests for every state.
- [x] 7.8 Full regression, evidence document. Not done: visual and keyboard check in a real browser at 360 and 1280 px (see phase-7-evidence.md).
## Open (not part of this spec)
- A live smoke test (`pytest -m live`) against real OpenAI: needs `OPENAI_API_KEY`.
- Real Supabase Storage verification of `SupabaseImageStore` and migration 0010.
- Removing storage objects on account deletion (needs the account deletion flow).
- Public avatars and shared cards: specs 09 and 11.
