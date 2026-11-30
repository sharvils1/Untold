# 06 Expression Studio and dynamic identity cards (P1)
## Goal
Turn the user's confirmed canonical identity (spec 05) into designed, private identity cards the user can browse, edit, regenerate and export. Cards are expressions of the identity, not a new source of truth. Nothing here changes the identity.
## Vocabulary
- **Card**: a user-owned record with a stable id. It has an append-only list of revisions. Its current content is its newest revision.
- **Card revision**: an immutable, hashed card content, with the identity revision it was built from.
- **Concept**: the set of canonical attributes a card is about, found by a **lens** (a rule that groups attributes: by category, by signature across categories, by the user's own words, by inference, or a single spotlight). A concept has a `concept_key`, the SHA-256 of its sorted attribute ids. There is no fixed list of card types: the concepts that exist depend on the attributes the user has.
- **Claim**: one canonical attribute copied onto a card revision (id, label, value, kind). A card says nothing else about the person.
- **Claim kind**: `stated` (the user wrote it), `observed` (an assistant reported it explicitly or mixed, and the user confirmed it) or `inferred` (an assistant inferred it, and the user confirmed it).
- **Art direction**: a structured choice of palette, motif and composition from closed vocabularies, plus a numeric seed. It is a direction for the renderer, not an image and not a claim.
- **Proposal**: a proposed card content (title, description, art direction, claim ids). The engine is the proposer in this spec. Any later proposer (a model, spec 07) produces the same structure and passes the same validator.
## Requirements
### Sources and honesty
1. Cards SHALL be built only from the caller's **active** canonical attributes (status `confirmed` or `edited`; never `removed`). Discoveries, reconciliation groups, evidence and raw pasted output SHALL NOT be card inputs.
2. A card SHALL show only its claims, text derived from them, and text the user wrote. The engine SHALL NOT add personality traits, biography, adjectives, ages, places, relationships or any statement that is not a claim's own label or value.
3. Engine-written title and description SHALL be **grounded**: the title is built only from claim labels and fixed separators; the description is a verbatim prefix of the claim values joined in order. A grounding check SHALL be part of proposal validation and SHALL run on every engine-sourced field before it is stored.
4. An `inferred` claim SHALL be marked as inferred everywhere it appears: on the card art (a word, not only a colour), in the description (prefix `Inferred:` when it is the only kind available; otherwise inferred claims are left out of the description), in the API and in the studio. A card SHALL never present an inference in the same way as a stated or observed claim.
5. Text the user writes SHALL be marked `user` (title, description, art). It passes the same checks as identity text (one line, length limits, no credential, no sensitive category) but is not grounded, because it is the user's own word. It SHALL be shown as "Written by you".
### Generation
6. `POST /api/cards/generate` SHALL create up to 6 new cards from distinct concepts. It requires `expected_identity_revision` equal to the current revision (409 `stale_identity` otherwise) and holds the identity lock while it reads, so the revision it records is the one it read.
7. The engine SHALL need at least 2 active attributes (422 `insufficient_identity` below that). With 2 or more it SHALL produce at least 3 distinct concepts.
8. Concepts SHALL be distinct: no two concepts have the same attribute set. A concept the user already has a card for (same `concept_key`) SHALL NOT be created again. Repeating a generation on an unchanged identity SHALL create nothing and say so (status 200, `created: []`).
9. A user SHALL have at most 24 cards (409 `card_limit`).
10. Generation SHALL NOT call an image or language model, and SHALL NOT write to any identity table, including snapshots. It SHALL work with no network access.
### Ownership, revision and provenance
11. Every card and revision SHALL belong to one user, enforced in the service and by Postgres RLS. Another user's card SHALL return 404.
12. Every card revision SHALL record `identity_revision` (the identity revision its claims were read at), `identity_hash` (the SHA-256 of the canonical snapshot content at that revision, equal to what a snapshot would hash to) and `snapshot_id` (an existing snapshot with that hash, or null). Generation SHALL NOT create a snapshot.
13. Card revisions SHALL be immutable and append-only. Editing and regenerating create revision n+1. Revision 1 is never changed.
14. A card SHALL report its **freshness** against the live identity: `current` when every claim still matches an active attribute's label and value, `outdated` when a claim's attribute was edited or removed. A card SHALL never silently follow identity changes: only an explicit regeneration moves it to the current identity.
15. Provenance for each claim SHALL be read live from the identity (spec 05 requirements 13 and 14) and returned only to the owner. A card revision stores no evidence, provider text or quote.
### Editing and regeneration
16. `PATCH /api/cards/{id}` SHALL let the user change title, description, art direction fields and the claim subset (only remove claims, never add, minimum 1), guarded by `expected_version` (409 `stale_card`). It writes a revision with origin `edited`. It carries over the previous revision's `identity_revision`, `identity_hash` and claim content. Engine-sourced text is re-derived from the remaining claims, user-sourced text is kept.
17. `POST /api/cards/{id}/regenerate` SHALL rebuild the card from the **current** identity: the same attribute ids that are still active, with their current text. Claims whose attribute was removed are dropped and reported. If none remain: 422 `claims_unavailable`. It requires `expected_version` and `expected_identity_revision`.
18. Regeneration SHALL be a pure function of (current attribute data, variant, kept user text). Variant defaults to the previous variant plus 1, and an explicit variant is allowed. The same inputs SHALL give byte-identical content and hash. If the new content hash and the identity hash both equal the current revision's, no revision is written (status `unchanged`). If only the identity moved, a new revision records the card against the current identity.
19. Regeneration SHALL keep user-sourced fields unless the body has `replace_my_text: true`.
20. The user SHALL be able to delete a card. Deletion removes the card and every revision. Erasing the identity (spec 05 requirement 10) SHALL also delete all the user's cards. Neither touches discoveries or identity attributes.
21. No path in this spec SHALL create, edit or remove a canonical attribute, a decision or a snapshot.
### Visibility
22. Cards SHALL be `private` and owner-only. Nothing in this spec makes a card public, shares it by link, or serves it to another user. There is no visibility control in the UI.
23. For later specs (09, 11), as a rule that this spec fixes now: a shared or public render SHALL be built from the allowlist serializer (spec 05) at share time, from attributes that are `public` and publicly eligible, never from the stored card content with fields removed. Card content stored here is owner-only and SHALL NOT be reused as a public payload.
### Rendering, responsiveness, export
24. Rendering SHALL be deterministic: `renderCardSvg(content, format)` is a pure function with no clock, randomness, DOM or network. The same content and format give the same bytes. The card text, stats and layout come from the renderer; no model draws identity text.
25. The renderer SHALL support the formats `portrait` (5:7, 900x1260), `square` (1:1, 1080x1080) and `story` (9:16, 1080x1920). Layout, text fitting and the number of visible claims SHALL adapt to the format. Text SHALL wrap by character budget and truncate with an ellipsis. No text SHALL leave its region at maximum field lengths (title 60, description 240, label 80, value 400, 8 claims).
26. Output SHALL be well-formed XML for any text, with escaping of `& < > " '`, and control characters removed.
27. The card SHALL render without any artwork asset. Art is drawn from the art direction (palette, motif, seed) by the renderer.
28. Cards SHALL have an accessible text alternative: `role="img"`, a `title` and a `desc` that list the title and every claim with its kind.
29. The studio SHALL scale a card to its container at every width from 320px, keep the card's aspect ratio, and never rely on hover. Exports: SVG (the renderer output) and PNG (browser canvas rasterization of that SVG) for the selected format. Neither export needs a server or a model.
### Studio experience
30. The studio SHALL have a gallery, a card page (preview, format choice, export, claims and evidence, edit, regenerate, history, delete) and an empty state that explains what is missing and links to the step that fixes it. It SHALL NOT show a control for anything not built (sharing, publishing, artwork generation).
31. Every control SHALL work with a keyboard only, have a visible focus ring and an accessible name. Motion SHALL stop under `prefers-reduced-motion`. Information SHALL never rely on colour alone.
32. Privacy: no log line SHALL contain card text, claim text or evidence. Request bodies of the edit endpoint SHALL NOT be logged.
## Acceptance criteria
- Unsupported claims: for random identities, every word of an engine title and description comes from claim labels and values; property test.
- Leakage: another user's card is 404 on every route; removed attributes never appear in generated or regenerated cards; no card payload contains evidence, provider names, source text or ids of sources.
- Staleness: after an identity edit a card reports `outdated`; regenerating with an old `expected_identity_revision` returns 409; a regenerated revision records the current identity revision and hash.
- Revision history: revisions are append-only, revision 1 is unchanged after edit and regenerate, triggers refuse update and delete.
- Determinism: same attributes give the same engine output and hashes, in any input order; regenerating twice with the same variant gives `unchanged`.
- Rendering: snapshot tests for 3 identities at the max field lengths in all 3 formats; the XML is well-formed for hostile text; private-attribute text absent from a rendering of a different card.
- Accessibility: keyboard and role assertions in component tests; reduced-motion CSS rule present; an automated visual check at 360 and 1280 px.
- Full regression suite passes.
## Out of scope
Public or shared cards, public profiles, social feed and connections, image generation (spec 07), avatars (spec 08), model-written text, autonomous agents, changing the identity from a card.
