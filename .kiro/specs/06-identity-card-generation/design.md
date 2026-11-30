# 06 Design
## Flow
`identity attributes (active)` -> **engine** (lens grouping, composition, art direction) -> **proposal** -> validator (structure, grounding, sensitive filter) -> `card_revisions` -> `renderCardSvg` (deterministic SVG) -> studio UI / SVG / PNG.
## Where the work happens
- `services/api/app/cards/engine.py`: pure. Lenses, composition, art direction, grounding check, hashing. No I/O, no clock, no randomness.
- `services/api/app/cards/{repository,service,routes,schemas}.py`: persistence, use cases, thin routes.
- `services/api/app/identity/service.py`: gains `identity_state(conn, user_id, lock)` (revision, active attributes, canonical hash, matching snapshot id). Cards read the identity only through it.
- `packages/card-renderer`: pure TypeScript SVG renderer, vocabulary file shared with the engine by a contract test.
- `apps/web/src/app/app/studio`, `components/studio`: the experience.
## Card content (format 1)
```
{ "format": 1, "lens": "category:interest", "variant": 0,
  "title": "...", "title_source": "engine|user",
  "description": "...", "description_source": "engine|user",
  "claims": [ {"attribute_id", "category", "label", "value", "kind": "stated|observed|inferred",
               "basis", "confidence": "0.800"|null } ],
  "art": {"palette", "motif", "composition", "seed", "source": "engine|user", "rationale"} }
```
Claims carry no visibility, evidence or provider. `confidence` is a fixed-point string like the snapshot format.
## Engine
Ranking of claims: basis rank (`user_stated` 0, `explicit` 1, `mixed` 2, `inferred` 3), then confidence descending, label, id.
Lenses, in priority order, each over the active attributes:
1. `signature`: the best-ranked attribute of each category, up to 5, needing at least 2 categories.
2. `category:<c>`: every category with at least 2 attributes, up to 6 claims, largest first.
3. `stated`: all authored attributes, when there are at least 2.
4. `inferred`: all inferred attributes, when there are at least 2.
5. `spotlight`: the 2 best-ranked single attributes.
Concepts with the same attribute set are collapsed (first lens wins). The first 6 not already owned are proposed. With n >= 2 attributes at least 3 survive: one group or the two spotlights always differ.
Composition (`compose`) is a function of (ordered attributes, lens, variant):
- Order: rank order, rotated left by `variant mod n`, so a variant changes which claim leads.
- Title: labels joined by one of 3 separators chosen by `variant mod 3` (` & `, ` · `, ` + `); one label stands alone; three or more give the first two plus `N more`. Truncated at 60 characters with an ellipsis.
- Description: the values of the non-inferred claims joined by a space, cut at a word boundary within 240 characters with an ellipsis. If only inferred claims exist, the prefix `Inferred: ` is added.
- Art direction: palette and motif from a fixed table keyed by the lead claim's category, advanced by `variant`; composition from the claim count (`centered` for 1 to 3, `framed` for 2 to 5, `ledger` for 3 to 8; rotated within the allowed ones by `variant`); `seed` is the first 8 hex characters of SHA-256 of `concept_key:variant`; `rationale` is a fixed sentence describing the rule, never a statement about the person.
Grounding (`check_grounded`): title equals the labels joined as above with an optional `N more` tail; description (minus `Inferred: ` and a trailing ellipsis) is a prefix of the joined values.
## Proposer contract
`Proposal = {lens, claim_ids, title, description, art}`. `validate_proposal(proposal, eligible)` checks: claim ids are active attributes of the caller, 1 to 8 claims, title 1 to 60, description 1 to 240, art values in the vocabularies, one line, no credential, no sensitive category, and (for engine-sourced fields) grounding. A model proposer (spec 07) must go through the same function and cannot mark fields `engine`; model text is `proposed` and needs the user's acceptance (decided in spec 07).
## Data (`0009_cards.sql`)
- `cards(id, user_id, concept_key, lens, version, current_revision, visibility 'private' only, created_at, updated_at)`, unique `(user_id, concept_key)`, unique `(id, user_id)`.
- `card_revisions(id, user_id, card_id, revision, origin generated|edited|regenerated, identity_revision, identity_hash, snapshot_id null, variant, content jsonb, content_hash, created_at)`, composite FKs to the owner, `snapshot_id` set null when a snapshot is erased.
- RLS: owner-only select, insert, and for `cards` update of `version` and `current_revision` and delete. Triggers: revisions are immutable (the one allowed change is `snapshot_id` to null by the foreign key); revisions can be deleted only with their card, by `identity_erase()` or with the account.
- `identity_erase()` is replaced so that it also deletes cards and returns `cards_deleted`.
- Every write takes the identity lock (`identity_profiles` row `for update`), which orders card writes against identity writes.
## API
`GET /api/cards`, `POST /api/cards/generate`, `GET /api/cards/{id}`, `GET /api/cards/{id}/provenance`, `GET /api/cards/{id}/revisions`, `GET /api/cards/{id}/revisions/{n}`, `PATCH /api/cards/{id}`, `POST /api/cards/{id}/regenerate`, `DELETE /api/cards/{id}`. Errors use the typed `{code, message, details?}` shape: `insufficient_identity`, `stale_identity`, `stale_card`, `card_limit`, `claims_unavailable`, `no_change`, `sensitive_category`, `not_found`.
## Renderer
`renderCardSvg(content, {format})` returns an SVG string. Regions are proportions of the format. Art region on top: gradient from the palette, seeded dust drawn with a 32-bit PRNG from `art.seed`, and the motif as a path drawing. Below it: title, description, claims. Compositions: `centered` (centred text, claims as lines), `framed` (inset frame, claims in a list), `ledger` (left aligned rows with kind tags). Rows that do not fit collapse into `+N more`. Numbers are fixed to 2 decimals. Fonts are system serif stacks so PNG output is consistent. Claim kind appears as a word tag (`YOUR WORDS`, `OBSERVED`, `INFERRED`) and a filled or hollow marker.
Export: SVG blob download; PNG by drawing the SVG into a canvas at the format's size.
## Studio UI
`/app/studio` gallery with a stage card and a grid; `/app/studio/[cardId]` detail. The card view is a figure that scales to its container, with `motion-safe` tilt and a `untold-rise` reveal, both off under reduced motion. Client components only for the viewer (format choice, export), the editor, regenerate and delete.
## Testing
Unit and property (engine), migration (RLS, immutability, erase, cascade), API integration (ownership, staleness, revisions, determinism, no leakage, log hygiene), renderer unit, snapshot and hostile-text tests, component tests, a Playwright visual check, then the full regression.
## Known limits
No real Supabase run (local PostgreSQL 17 and a shim). No real provider output (test-authored attributes only). PNG export is verified in Chromium through Playwright only if a browser is installed locally.
