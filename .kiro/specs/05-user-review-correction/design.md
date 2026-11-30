# 05 Design: canonical identity engine

Builds on 0003 (submissions), 0005 (discoveries, review slice), 0007 (reconciliation). Migration `0008_canonical_identity.sql`. (There is no 0004; numbering continues.)

## Layers and the one-way flow
```
discoveries (AI proposals, per source)      reviewed by user (5.0, done)
   -> reconciliation groups + decisions     user's notes about comparisons (spec 04)
      -> [explicit promotion]
         canonical identity (attributes)    the user's statements        <- also [explicit authoring]
            -> snapshots (immutable)
            -> public preview (allowlist)
```
No table in a layer is written by a layer to its left except through the two explicit endpoints. Reconciliation and review code never import identity code.

## Data model (`0008_canonical_identity.sql`)

All tables: RLS enabled, owner-only (`user_id = (select auth.uid())`), composite FKs `(x_id, user_id)` so a row can never point at another user's data. `authenticated` gets only the grants named.

### `identity_profiles` (one row per user, created lazily)
`user_id pk -> auth.users on delete cascade`, `revision integer not null default 0`, `updated_at`.
Grants: select, insert (revision = 0), update(revision, updated_at). Trigger: `revision` may only become `old.revision + 1`. The row is the per-user lock (`select ... for update`) and the optimistic counter.

### `identity_attributes`
| column | notes |
|---|---|
| `id uuid pk`, `user_id` | unique `(id, user_id)` |
| `attr_key text` | promoted: group key (`accept`, `edit`) or `group_key~<8 hex of sha256(normalized value)>` (`keep_multiple`); authored: `authored/<id>`. Partial unique `(user_id, attr_key) where status <> 'removed'` |
| `origin` | `promoted` or `authored`, immutable |
| `category` | the nine categories of 0005, immutable |
| `label` (1..80), `value` (1..400) | one line, no control chars |
| `original_label`, `original_value` | text at entry, immutable |
| `basis` | `explicit mixed inferred user_stated`, immutable. `user_stated` iff authored (check) |
| `confidence numeric(4,3) null` | null iff authored (check), immutable |
| `status` | `confirmed edited removed` |
| `visibility` | `private public connections` (API offers the first two); `removed` implies `private` (check) |
| `version integer` | starts 1, +1 per update (trigger) |
| `promoted_decision_id bigint null` | `references reconciliation_decisions(id) on delete set null`; partial unique `(user_id, promoted_decision_id, attr_key)` |
| `promoted_run_id uuid null`, `promoted_group_key text null` | informational, no FK (runs are immutable, kept) |
| `created_at`, `updated_at`, `removed_at` | |

Check: `origin='promoted'` requires `promoted_group_key is not null`; `origin='authored'` requires null decision/run/group.
Grants: select, insert, update(`label, value, status, visibility, version, updated_at, removed_at`).
Insert policy `with check`: owner, `status='confirmed'`, `visibility='private'`, `version=1`.

Trigger `before update` (invariants enforced below the API as defence in depth):
1. `version = old.version + 1`.
2. If not removed: `status = 'confirmed'` iff `(label,value) = (original_label, original_value)`, else `'edited'`.
3. Removal (`status='removed'`) forces `visibility='private'`; `removed_at` set; leaving `removed` clears it.
4. If `(label,value)` changed and `old.visibility='public'` then `new.visibility` must be `'private'`.
5. Immutable columns cannot change (they are not granted; the trigger also guards the owner role). The one exception is `promoted_decision_id` becoming null, which the foreign-key action does when spec 04's purge trigger deletes a decision; that update changes nothing else and does not bump `version` or write history.

### `identity_attribute_sources`
`id`, `user_id`, `attribute_id`, `discovery_id uuid null`, `role` (`chosen` | `supporting`), `position`.
- FK `(attribute_id,user_id) -> identity_attributes on delete cascade`.
- FK `(discovery_id,user_id) -> discoveries (id,user_id) on delete set null (discovery_id)` (PostgreSQL 15+, as on Supabase). Deleting a discovery by any path nulls the pointer; nothing else about the discovery is stored. `discoveries` has `unique (id, user_id)` since 0007.
- Unique `(attribute_id, position)`. Grants: select, insert only. Trigger blocks `update` except `discovery_id -> null` (done by the FK action, which runs as the owner).
- Support state is computed, never stored: an authored attribute is `authored`; otherwise `supported` if any link points at an existing, non-rejected discovery; else `source_rejected` if any link still points at a (rejected) discovery; else `source_deleted`. A promoted attribute always has at least one link row, so it is never `authored` by accident.

### `identity_revisions` and `identity_attribute_history`
- `identity_revisions(id bigint identity, user_id, revision integer, action, created_at)`, unique `(user_id, revision)`. `action`: `promote author edit visibility remove restore`.
- `identity_attribute_history(id bigint identity, user_id, revision_id, attribute_id, action, before jsonb null, after jsonb, created_at)`; `before`/`after` hold `{label, value, visibility, status}`.
- Grants: select, insert. Triggers forbid UPDATE and DELETE except under the wipe flag or when the owning user no longer exists (account deletion cascade).

### `identity_snapshots`
`id`, `user_id`, `version integer` (unique per user, +1), `revision integer`, `content jsonb`, `content_hash char(64)` (check hex), `attribute_count`, `created_at`. Unique `(id, user_id)`. Grants: select, insert. Triggers: UPDATE always raises; DELETE only under the wipe flag or account deletion. `service_role` is subject to the same triggers.

### Erase
`public.identity_erase()` `security definer`, `search_path=''`, granted to `authenticated`: sets local flag `untold.identity_erase='on'`, deletes the caller's (`auth.uid()`) snapshots, history, revisions, sources, attributes, profile; returns counts. Nothing else deletes these rows.

## Promotion algorithm (`identity/service.promote`)
In one request transaction:
1. Take the per-user lock (profile row `for update`, created if missing). Take the reconciliation advisory lock too (same key as `reconciliation.repository.lock_user`) so a concurrent run cannot interleave.
2. `reconciliation.service.promotion_source(conn, user_id, group_id)` (read only, and it takes `for share` locks on the member discoveries, so a concurrent rejection waits for the promotion to commit and is then reflected live as `source_rejected`) returns: group (key, kind, category, run id, fingerprint, basis, confidence), its members with live discovery state, the newest current decision, whether the latest run is stale. Identity code never reads reconciliation tables.
3. Eligibility checks, in order, each with a typed error: group exists for this user (404) -> `run_id` is the latest and not stale (409 `stale_run`) -> `decision_id` is the newest current decision (409 `decision_changed`) -> action eligible (422 `not_promotable`) -> every chosen/member discovery exists and not rejected (422 `source_unavailable`) -> `confirm` is true (422) -> no active attribute with the key (409 `already_in_identity`, with its id) -> decision not already promoted (409 `already_promoted`).
4. Build attribute drafts (pure function `identity/rules.py::drafts_from_decision`):
   - `accept`: label/value = the chosen discovery's current text; category = group category; source chosen = that discovery; for `agreement` groups the other members are `supporting` links. basis/confidence: agreement uses the group's combined basis/confidence; otherwise the chosen claim's own.
   - `keep_multiple`: one draft per chosen discovery, same rule per claim.
   - `edit`: label/value = decision's edited text; sources = all group members (`supporting`); basis = group basis; confidence = group confidence, or the lowest member confidence when the group has none (contradiction, variation).
   All drafts: `status confirmed`, `visibility private`, `original_* = text`. Text is re-validated (`clean_text`) and run through the sensitive filter.
5. Insert attributes, sources, one revision, history rows; bump profile revision. Return the attributes.
Any failure rolls the whole request back.

Decisions never change. Promotion never writes to `discoveries` or reconciliation tables.

## Authoring, edit, remove, restore, visibility
All via one internal `_mutate(conn, user, attribute_id, expected_version, change)`:
lock profile -> load attribute (404 if absent or not owned, same response) -> compare `expected_version` (409 `stale_attribute`) -> validate -> update -> history row -> revision. A no-op returns 422 `no_change` and writes nothing.
- Visibility `public` requires `confirm_public: true` (422 `confirmation_required`), active status, and support in {authored, supported} (422 `source_unavailable`).
- `connections` is rejected (422 `not_available`).
- Removal sets `private` first. Restore recomputes status from text, keeps `private`, and fails with 409 if the key is taken.

## Snapshots
`identity/snapshot.py` (pure): `build_content(attributes) -> dict`, `canonical_json(content) -> str`, `content_hash(...)`.
- Includes only active (`status <> removed`) attributes, sorted by `(category, attr_key, id)`. Per attribute: `id, key, category, label, value, basis, confidence, visibility, origin, edited`. Floats rendered with fixed precision (`confidence` as a 3-decimal string) so the hash is platform independent.
- Content has `format: 1`, `attributes: [...]`, nothing else. No timestamps, no user id, no evidence, no providers.
- Canonical JSON: `sort_keys`, separators `(",", ":")`, `ensure_ascii=False`, UTF-8. Hash = SHA-256 hex.
- Service: lock, check `expected_revision == profile.revision` (409 `stale_identity`), empty -> 422 `empty_identity`, same hash as newest -> `unchanged`, else insert version `n+1`. Saving a snapshot does not bump the revision (it records one, it does not change the identity).
- Snapshot reads return stored content verbatim. Reads never recompute.

## Public preview
`identity/serializer.py::public_view(rows)` builds output by copying `id, category, label, value` from rows that are active, `visibility='public'` and support in {authored, supported}. Allowlist only, never "serialize then strip". The route is owner-authenticated, and is the only consumer until spec 09/11 add other relations.

## Rejected and deleted sources, summarised
| Event | Source link | Attribute | Public preview | Promotion |
|---|---|---|---|---|
| discovery rejected (review) | stays; support shows `source_rejected` | stays, user's statement | excluded | blocked (stale run, and `source_unavailable`) |
| discovery un-rejected | stays | `supported` again | included if public | decision must still be current |
| discovery edited | stays | unchanged text (canonical text is the user's) | unchanged | run becomes stale |
| import deleted | pointer set null; evidence gone | stays, `source_deleted` | excluded | decision and group purged by 0007 |
| attribute removed | stays | `removed`, private | excluded | new promotion allowed (explicit) |
| erase identity | gone | gone | gone | n/a |

## API
All owner-only; another user's id is a 404. Errors are `{code,message,details?}`; request bodies are never logged.
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/identity` | revision, active attributes (no evidence), removed attributes, newest snapshot summary |
| GET | `/api/identity/attributes/{id}` | detail: sources with live evidence, history |
| POST | `/api/identity/promotions` | `{group_id, run_id, decision_id, confirm}` |
| POST | `/api/identity/attributes` | author `{category,label,value}` |
| PATCH | `/api/identity/attributes/{id}` | `{expected_version, label?, value?, visibility?, confirm_public?}` |
| POST | `/api/identity/attributes/{id}/remove`, `/restore` | `{expected_version}` |
| GET | `/api/identity/revisions` | revision list with per-attribute changes |
| GET / POST | `/api/identity/snapshots` | list; save `{expected_revision}` |
| GET | `/api/identity/snapshots/{id}` | stored content |
| GET | `/api/identity/public-preview` | allowlist projection |
| POST | `/api/identity/erase` | `{confirm: true}` |

## Web
`/app/identity` (current identity, two sections, author form), `/app/identity/[attributeId]` (detail: evidence, history, edit, visibility confirmation, remove or restore), `/app/identity/versions` (save, list, revision history), `/app/identity/versions/[snapshotId]`. Reconcile cards gain "Add to my identity" on eligible decisions. All calls through `lib/api/client.ts` and server actions. Copy and theme in `copy/haunted.ts`.

## Testing
- Migration: RLS select/insert/update per table as `authenticated`; cross-user denied; composite FK blocks foreign links; immutables; trigger invariants as owner role; snapshot/history immutability including `service_role`; `identity_erase`; account deletion cascade.
- Unit: `rules.py` (drafts per action, status derivation, support state), `snapshot.py` (determinism, ordering, no forbidden keys).
- Integration (API): nothing auto-promoted; every ineligible case; evidence integrity; rejected and deleted cases; stale writes and concurrent writers (threads); visibility and public preview; erase.
- Property: identity invariants over action sequences on real PostgreSQL; snapshot hash invariant under permutation.
- Web component tests; Playwright journey.
