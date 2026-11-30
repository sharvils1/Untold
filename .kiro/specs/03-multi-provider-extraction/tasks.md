# 03 Tasks

- [x] 3.1 `extract_json` parser. Tests: unit cases + Hypothesis (never raises; embedded document recovered).
- [x] 3.2 Prompt templates + `GET /api/extraction/prompt`. Tests: snapshot of prompt, contains forbidden-category instruction and schema version.
- [x] 3.3 Migration `0003` + repository. Tests: integration RLS owner-only.
- [x] 3.4 `POST /api/extraction/imports` (replaces `/submissions`; no replace semantics, chunk conflicts are rejected) with size limit, partial-success handling, replace semantics. Tests: integration.
- [x] 3.5 List (`GET /api/extraction/imports`) and delete (`DELETE /api/extraction/imports/{extraction_id}`) endpoints. Tests: integration incl. cross-user 404.
- [ ] 3.6 Capture two real provider outputs manually, scrub, add as fixtures. Tests: parser + validation on fixtures. (Requires the user to run the prompt; do not synthesize.) **Blocked, 0 of 3 providers tested:** the agent has no ChatGPT, Claude or Gemini session. See `docs/kiro-usage/phase-3-evidence.md` for the trial protocol and results table.
- [x] 3.7a Web: provider picker (`/app/summon`) and prompt page with copy block (`/app/summon/[provider]`). Tests: component tests + E2E.
- [x] 3.7 Web: paste area (`/app/summon/[provider]/import`), validation and progress states, incomplete-chunk state, error display. Tests: component tests + E2E.
- [x] 3.8 Delete an import and its discoveries (owner), hard deletion via migration `0006`, with storage of nothing else to clean. Tests: integration (cross-user, repeat, cascade, RLS, rejected vs deleted), component, E2E.
