# 03 Tasks

- [ ] 3.1 `extract_json` parser. Tests: unit cases + Hypothesis (never raises; embedded document recovered).
- [ ] 3.2 Prompt templates + `GET /api/extraction/prompt`. Tests: snapshot of prompt, contains forbidden-category instruction and schema version.
- [ ] 3.3 Migration `0003` + repository. Tests: integration RLS owner-only.
- [ ] 3.4 `POST /submissions` with size limit, partial-success handling, replace semantics. Tests: integration.
- [ ] 3.5 List/delete endpoints. Tests: integration incl. cross-user 404.
- [ ] 3.6 Capture two real provider outputs manually, scrub, add as fixtures. Tests: parser + validation on fixtures. (Requires the user to run the prompt; do not synthesize.)
- [ ] 3.7 Web: provider picker, copy block, paste area, error display. Tests: component tests + E2E.
