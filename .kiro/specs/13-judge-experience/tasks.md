# 13 Tasks

- [x] 13.1 Path data and `/judges` landing + `/judges/[slug]`. Tests: component (six paths, links, one h1, no skipped levels, repo paths exist), Playwright desktop and 375 px.
- [x] 13.2 Footer and nav links. Tests: existing shell tests updated.
- [x] 13.3 `people.py` community data and `judge_replies.py`. Tests: pytest (unique handles/emails, every person has a private statement, replies validate against the API schema, evidence marked synthetic).
- [x] 13.4 Seed: judge journey. Tests: run against the local stack, check state through the API.
- [x] 13.5 Seed: idempotent social graph and Circles. Tests: second run changes nothing.
- [x] 13.6 Privacy check over every seeded profile. Tests: public responses contain no private label.
- [x] 13.7 Docs: `docs/demo/README.md`, `docs/demo/judge-provisioning.md`.
- [x] 13.8 Public read-only demo routes under `/judges/demo/*` (discover, reconcile, cards, avatars, people), path-themed. Tests: component (read-only, labelled, allowlist, squatter, honest empty states), static scan (no authenticated client, no writes, no links into `/app`).
- [x] 13.9 `export_judge_demo.py`, `judge-demo.generated.json`, shared `decision_for`. Tests: pytest drift check, privacy and synthetic-marking checks.
- [x] 13.10 Judge paths rewritten so every step stays in the public demo; proxy 404 for unknown demo handles. Tests: component, Playwright.
- [x] 13.11 Seeded Playwright suite (`pnpm e2e:judges`): six paths at desktop and 360 px, crawl, anonymous API refusals, avatars, a signed-in user's data never shown.
