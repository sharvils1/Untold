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
