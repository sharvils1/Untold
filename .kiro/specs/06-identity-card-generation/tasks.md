# 06 Tasks
- [x] 6.1 Spec 06 rewritten (requirements, design, tasks). Tests: none (document).
- [x] 6.2 Migration `0009_cards.sql`: cards, card_revisions, triggers, RLS, erase function. Tests: migration integration (RLS, cross-user, immutability, cascade, erase, account delete).
- [x] 6.3 Pure engine `cards/engine.py` with lenses, composition, art direction, grounding, hashing. Tests: unit, property (grounding, permutation, determinism), vocabulary contract.
- [x] 6.4 Identity state read for cards, cards repository, service, routes, schemas. Tests: integration (generate, ownership, staleness, edit, regenerate, revisions, delete, erase, no leakage, logs).
- [x] 6.5 `packages/card-renderer`: deterministic SVG renderer, 3 formats, 3 compositions, 8 motifs. Tests: unit, snapshot, hostile text, XML validity, fit limits.
- [x] 6.6 Web client, copy and studio pages with the viewer, editor, regenerate, delete, export. Tests: component and page tests.
- [x] 6.7 Visual and accessibility check at 360 and 1280 px, keyboard and reduced motion. Tests: Playwright if a browser is available.
- [x] 6.8 Full regression, documentation, evidence document.
## Open (not part of this spec)
- Artwork generation and model-written text: spec 07.
- Public or shared cards: specs 09 and 11, using the allowlist rule in requirement 23.
- Real Supabase verification of migration 0009. Real provider output.
