# 05 Design

## Data (`0005_identity.sql`)
- `identity_attributes(id uuid pk, user_id, attr_key text, category, label, value, evidence jsonb, confidence, status, visibility, origin_group_id, updated_at, unique(user_id, attr_key))`
- `attribute_history(id, attribute_id, user_id, change jsonb, created_at)`
- `review_decisions(user_id, group_id, decision, chosen_claim jsonb, created_at)` keyed by group id from spec 04.
RLS owner-only on all three.

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/identity` | own confirmed identity |
| POST | `/api/identity/review` | `{group_id, action: confirm|edit|reject|resolve, payload}` |
| PATCH | `/api/identity/attributes/{id}` | edit label/value, visibility |
| POST | `/api/identity/attributes` | add custom |
| DELETE | `/api/identity/attributes/{id}` | delete |
| DELETE | `/api/identity` | wipe identity (drafts, submissions, history) |
| GET | `/api/identity/attributes/{id}/evidence` | owner-only evidence |

## Rules
- Visibility change to `public` requires `confirm_public: true` in the body, else 422.
- History row written in the same transaction as the change.
- Web: review screen with `AttributeChip`, `ContradictionPair`, `EvidenceDrawer` (design-system.md).

## Testing
- Unit: state transitions (proposed→confirmed/edited/rejected, restore).
- Property: any sequence of review actions leaves each attribute with exactly one valid status and a history entry per change.
- Integration: persistence, rebuild does not clobber identity, cross-user 404, public-without-confirm 422.
- E2E: review a draft containing a contradiction.
## First slice delivered in milestone 2 (per-source review, before reconciliation)
Spec 04 (reconciliation) does not exist yet, so review starts from one source: `discoveries(id, user_id, submission_id, attr_id, category, label, value, original_label, original_value, evidence jsonb, basis, confidence, status, visibility, edited_at)` (`0005_source_discoveries.sql`). Unique `(submission_id, attr_id)`. Owner-only RLS; `authenticated` may UPDATE only `label, value, status, edited_at`; `original_*`, `evidence`, `basis` are immutable provenance.
API: `PATCH /api/review/discoveries/{id}` `{action: confirm|reject|edit, label?, value?}`. Confirm of an unedited item gives `confirmed`; confirm of an edited item stays `edited`; edit gives `edited` and keeps the original; reject gives `rejected` and stays restorable by confirming. Visibility stays `private`; changing it is not offered until the public-confirmation rule (requirement 10) is built.
When spec 04 lands, `discoveries` feed the draft and the later `identity_attributes` table (migration 0008 or later: 0005 is this slice, 0006 import deletion, 0007 reconciliation).
## Interaction with spec 04 (milestone 4)
Reconciliation decisions (econciliation_decisions, migration 0007) record accept, edit, keep_multiple, reject and defer on cross-source groups. They are append-only and do **not** create or change identity_attributes, discovery statuses or visibility. Promoting an accepted group into the confirmed identity is a spec 05 task (5.2/5.3) and must be an explicit step, never a side effect of a reconciliation decision.
