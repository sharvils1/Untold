# 05 Canonical identity engine (P0)

## Goal
The user's confirmed identity is a separate, versioned, user-owned record. Information enters it only by an explicit user act. AI proposals (discoveries), cross-source comparison (reconciliation) and the confirmed identity are three different things and stay separate.

## Vocabulary
- **Discovery**: an AI-proposed attribute from one pasted reply (spec 03). Reviewed per source (task 5.0, done).
- **Group / decision**: a cross-source comparison and the user's recorded choice about it (spec 04). A decision is a note, not an identity.
- **Canonical attribute**: a statement the user has put into their identity. `origin` is `promoted` (from a decision) or `authored` (typed by the user). Proposed information never lives in this table.
- **Source link**: a pointer from a promoted attribute to a discovery that supports it. Evidence is read live through the link.
- **Revision**: one user action on the identity (profile counter, +1 each).
- **Snapshot**: an immutable, hashed copy of the user's statements at a revision.

## Requirements

### Entry into the identity
1. Nothing SHALL enter the canonical identity except (a) `POST /api/identity/promotions` or (b) `POST /api/identity/attributes`. Importing, reviewing a discovery, reconciling and recording a decision SHALL NOT create, change or remove a canonical attribute.
2. A decision is **eligible for promotion** only when all hold: its action is `accept`, `edit` or `keep_multiple` (not `reject`, `defer`); it is the newest decision for its group; the group belongs to the latest reconciliation run; that run is not stale (inputs unchanged, so no source has since been rejected, deleted, edited or added); every chosen discovery still exists and is not `rejected`; the group's attribute is not already active in the identity.
3. Promotion SHALL require the body `confirm: true`, the `decision_id` the user saw and the `run_id`. A mismatch SHALL return 409 and change nothing. Promoting the same decision twice SHALL be refused (409 `already_promoted`).
4. Promotion SHALL produce: `accept` → one attribute with the chosen claim's wording; `keep_multiple` → one attribute per chosen claim; `edit` → one attribute with the user's wording. Contradictions are never resolved by the system: a contradiction group can only be promoted after the user chose, kept several, or wrote their own.
5. A promoted attribute SHALL start `private`, status `confirmed`, and carry its source links, the decision id, group key, run id, `basis` and `confidence` (rules in design).
6. The user SHALL be able to write an attribute directly (`origin: authored`, basis `user_stated`, confidence `null`) in any allowed category. It starts `private`.

### Editing, removal, correction
7. The user SHALL edit label and value. Status is derived: `confirmed` when the text equals the text at entry, otherwise `edited`. The text at entry is kept (`original_label`, `original_value`).
8. Editing the text of a `public` attribute SHALL return it to `private`.
9. The user SHALL **remove** an attribute. Removal is soft: the attribute leaves the identity, snapshots and every public view, becomes `private`, stays in history, and can be **restored** (restored attributes come back `private`). Restoring SHALL fail if an active attribute with the same key exists.
10. The user SHALL be able to erase the whole canonical identity (attributes, links, revisions, history, snapshots). It does not delete discoveries or imports (those have their own deletion, spec 03).
11. Authored and edited text SHALL pass the same checks as discovery edits: one line, length limits, no credential, and no sensitive category (privacy rule 7).

### Provenance and evidence
12. Every promoted attribute SHALL keep at least one source link at creation. A link can only point at the same user's discovery.
13. Evidence, provider, quote and the AI's wording SHALL be shown only to the owner and SHALL be read live from the linked discoveries. The identity stores no copy of evidence.
14. Source links SHALL be immutable. Each attribute SHALL show a **support state**: `authored`, `supported` (at least one linked discovery exists and is not rejected), `source_rejected` (links exist, all linked discoveries rejected) or `source_deleted` (no linked discovery remains).
15. WHEN a linked discovery is **rejected**: the attribute stays (it is the user's confirmed statement), shows `source_rejected`, and is excluded from public views until the user acts. A rejected discovery SHALL never be promotable, and any group containing it makes the reconciliation stale.
16. WHEN a linked discovery is **deleted** (import deletion, spec 03; or account deletion): the link's discovery reference becomes null, evidence is gone with it, the attribute stays marked `source_deleted`, and is excluded from public views. The evidence and the assistant's original wording of that source SHALL NOT be recoverable through the identity. The user's own confirmed statement (which may equal that wording) is kept, with its history, until the user removes or erases it, and the UI SHALL say so. The old decision and group are purged by spec 04, so the deleted source can never be promoted again.
17. A rejected or deleted source SHALL never reappear in the identity silently: no code path re-links, re-promotes or revives it. Un-rejecting a discovery (confirming it) restores `supported`. That is an explicit user act in review.

### Confidence and basis
18. Every attribute SHALL show `basis` (`explicit`, `mixed`, `inferred`, or `user_stated`) and `confidence` (0 to 1, or `null` for authored). Basis and confidence are fixed at entry and are never raised by editing or by the system.

### Visibility
19. Visibility is `private` (default) or `public`. (`connections` exists in the schema but is not offered until spec 10; the API rejects it.)
20. Setting `public` SHALL require `confirm_public: true` and the attribute SHALL be named in the confirmation step in the UI. The attribute must be active and supported (`authored` or `supported`). Only the owner can change visibility.
21. "Public" means **eligible**: nothing is served to other users in this spec. `GET /api/identity/public-preview` (owner-only) returns what an allowlist serializer would expose: `id`, `category`, `label`, `value` of active, public, supported attributes. Evidence, sources, basis, confidence, history, status, visibility flags of other attributes are never included.

### Concurrency and history
22. Every attribute mutation SHALL carry `expected_version`. A stale version SHALL return 409 `stale_attribute` and change nothing, including no revision.
23. Every mutation SHALL write exactly one revision (profile counter +1) and one history row per changed attribute, in the same transaction. Mutations of one user are serialized.
24. The user SHALL see per-attribute history and the revision list (what changed, before and after text, when).

### Snapshots
25. The user SHALL save a **snapshot**. It SHALL contain only the user's active statements (`attribute id`, key, category, label, value, basis, confidence, visibility, origin, edited). It SHALL NOT contain evidence, provider names, source ids, decision ids or `user_id`.
26. Snapshot content SHALL be deterministic: the same active statements give byte-identical canonical JSON and the same SHA-256, regardless of insertion order or time. Saving when the newest snapshot has the same hash SHALL return it with `status: unchanged` and create no version.
27. Snapshots SHALL be immutable: never updated or deleted by any role, except by erasing the whole identity or deleting the account.
28. Saving a snapshot SHALL require `expected_revision` equal to the current revision (409 `stale_identity` otherwise), so the saved version is exactly what the user saw. An empty identity cannot be saved (422).
29. Snapshots are read-only history. No revert is offered.

### Experience
30. The identity page SHALL show the current identity, separate sections for "from your assistants" and "written by you", basis ("Stated" / "Inferred" / "Written by you"), support state, visibility, and a link to detail. Detail SHALL show evidence per source, history, edit, visibility control with confirmation, and removal.
31. The page SHALL offer previous versions and the revision history, and the reconciliation screen SHALL offer "Add to my identity" only for eligible decisions. No control is shown for something not built.
32. Everything is private by default and the UI says so.

## Acceptance criteria
- Reconciling, deciding and importing leave the identity empty (tested).
- A rejected or deleted source cannot be promoted and never appears in the public preview.
- Two concurrent edits with the same `expected_version`: one succeeds, one gets 409.
- Snapshot hash is stable under reordering (property test) and rows cannot be updated or deleted (tested as `authenticated` and as the table owner).
- A `private` attribute never appears in the public preview (tested), and evidence never appears outside owner endpoints.
- Cross-user access returns 404 on every owner endpoint, and RLS blocks cross-user rows.
- Playwright covers: import, reconcile, decide, promote, view evidence, edit, author, make public with confirmation, remove, restore, save a version, view history.

## Non-goals
Social feeds, connections, matching, image generation, publishing of profiles (spec 09), cards (spec 06), automatic promotion, automatic contradiction resolution, revert to a snapshot, per-attribute permanent erasure (use erase-all), real-provider verification (task 4.9, spec 03 task 3.6).
