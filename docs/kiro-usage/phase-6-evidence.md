# Phase 6 evidence: Expression Studio and dynamic identity cards (spec 06)

All data in these tests is test-authored. Nothing here used real assistant output, real Supabase or a real image model.

## What was built
- Spec 06 rewritten (requirements, design, tasks): dynamic concepts, grounding rule, provenance, revisions, privacy, formats.
- Migration `0009_cards.sql`: `cards`, `card_revisions`, owner-only RLS, immutable revisions, `identity_erase()` also deletes cards.
- `services/api/app/cards`: pure engine, repository, service, routes (`/api/cards`). Reads the identity through `identity.service.identity_state`; writes nothing to identity tables.
- `packages/card-renderer`: deterministic SVG renderer (3 formats, 3 compositions, 8 motifs, 8 palettes).
- Web: `/app/studio` gallery and `/app/studio/[cardId]` (preview, formats, SVG and PNG export, evidence, edit, regenerate, history, delete).

## Verification run
| Check | Result |
|---|---|
| API suite (`pytest`) | 866 passed, 2 skipped (live tests) |
| Card tests added | engine unit and property (19), migration (13), API (34) |
| Renderer (Vitest) | 36 passed, 9 file snapshots |
| Web (Vitest) | 192 passed, 1 skipped |
| `tsc`, `eslint`, `prettier --check`, `ruff` | clean |
| `next build` | passes, both studio routes built |
| Browser check (`apps/web/qa/cards-qa.mjs`, Microsoft Edge 158) | no failures at 360, 768 and 1280 px: no horizontal overflow, aspect ratio kept, every tab stop has a name, focus ring and 40px+ target, animation stops under reduced motion, PNG rasterization of 9 renderer outputs is non-empty |

## Not verified
- Real Supabase: migration 0009 ran on local PostgreSQL 17 with a Supabase shim only.
- The browser check used the real page markup and stylesheet but did not sign in; pages were not exercised against a live API in a browser.
- Real provider output: attributes are test-authored.
- Screen reader behaviour was not tested by hand. Accessibility claims rest on roles, names, focus and automated checks.