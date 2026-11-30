# 04 Design
## Eligibility
`proposed`, `confirmed`, `edited` discoveries. `rejected` is excluded (restoring it is an explicit user action that makes the next run include it). Deleted imports are gone by cascade.

## Canonical attribute model
Pure, in `app/reconciliation/engine.py`. No database types.
```
Observation { discovery_id, extraction_id, provider, extraction_complete, category, attr_id,
              label, value, basis, confidence }            # input (evidence is joined on read)
Claim       = Observation fields + nothing derived
Group { group_key, kind, category, pair_id|None, basis, confidence|None, independent_providers,
        ambiguity[], proposed_discovery_id|None, claims[], group_fingerprint }
```
`group_key` = `<category>/<smallest normalized id in the group>` or `<category>/pair:<pair_id>`. It is derived only from the group's own observations.

## Normalization (`app/reconciliation/compat.py`)
- Text: NFKC, casefold, non-alphanumerics become spaces, tokens, drop a small stopword list, strip one trailing `s` from tokens longer than 3.
- Negators (`not no never dont doesnt isnt arent wont cant cannot without`) set a `negated` flag and are removed from the content tokens.
- `id key` = attr id minus the category prefix (`communication-style-direct` in `communication_style` gives `direct`); if nothing remains, the full id. `label key` = normalized label tokens joined by `-`.

## Grouping
1. Sort observations by `(category, provider, extraction_id, discovery_id)`.
2. Union-find per category over `id key` and `label key` links. The partition does not depend on input order.
3. Opposite pairs (`opposites.py`, label-token match only, a negated label has no side): introversion (introvert / extrovert), planning (planner / spontaneous), chronotype (morning, lark / night, owl), outlook (optimist / pessimist). For each category and pair, if some source states side A and a different source states side B, every sided observation of that pair and category is united into one group flagged `pair_id`.

## Classification
Let S = distinct sources in the group.
- `|S| = 1`: `unique`. If its claim values are not all compatible, add ambiguity `internal_difference`.
- else if `pair_id` or any two claims from different sources are a negation pair: `contradiction`.
- else values clustered by compatibility (transitive): one cluster `agreement`, more `variation`.

Compatible(a, b): same negation flag and (normalized equal or token Jaccard >= 0.6). Negation pair: different negation flag and Jaccard of content tokens >= 0.6. Tokens empty on both sides are compatible only if the raw normalized text is equal.

## Proposed value, confidence, basis
- Representative = best claim by `(-confidence, basis rank explicit<mixed<inferred, provider, extraction_id, discovery_id)`. Used only for `agreement` and `unique`; the proposal is its verbatim label and value.
- Confidence as in requirement 12, rounded to 3 decimals with the inputs sorted first.
- `not_observed_by` is computed on read: complete sources of the run with no claim in the group.

## Fingerprints
- `input_fingerprint` = sha256 of `[ALGORITHM_VERSION, sorted (discovery_id, extraction_id, provider, category, attr_id, label, value, basis, confidence)]`. Status is not included, so confirming a discovery does not make a run stale; rejecting one does (it leaves the set), and editing does (value changes).
- `group_fingerprint` = sha256 of `[ALGORITHM_VERSION, group_key, kind, sorted (discovery_id, label, value)]`.
- `ALGORITHM_VERSION = "1"`. Changing rules changes fingerprints, so old decisions become outdated instead of silently applying to different semantics.

## Data (`0007_reconciliation.sql`; 0006 is deletion)
- `alter table discoveries add unique (id, user_id)` (new constraint, 0005 untouched) so reconciliation rows can reference a discovery together with its owner.
- `reconciliation_runs(id, user_id, version, algorithm_version, input_fingerprint, source_count, observation_count, created_at)`, unique `(user_id, version)`, unique `(id, user_id)`. Insert and select only.
- `reconciliation_groups(id, run_id, user_id, position, group_key, kind, category, pair_id, basis, confidence, independent_providers, ambiguity text[], proposed_discovery_id, group_fingerprint)`. Composite FK to the run.
- `reconciliation_members(group_id, user_id, discovery_id, position)`. Composite FKs to the group and to `discoveries (id, user_id)`.
- `reconciliation_decisions(id bigint identity, user_id, run_id, group_key, group_fingerprint, action, chosen_discovery_ids uuid[], member_ids uuid[], edited_label, edited_value, created_at)`. Insert and select only. Checks: action-specific shape, `chosen <@ member_ids`.
- Trigger `discoveries_purge_reconciliation` (security definer, `search_path = ''`, before delete on discoveries): deletes decisions whose `member_ids` contain the discovery and the groups (with their members) that contain it. It fires for every deletion path (import delete cascade, account delete).
- No content is stored in runs or groups beyond ids, keys, kinds and numbers. Labels and values are read from `discoveries` at display time.
- All tables: RLS owner-only, `authenticated` has no UPDATE and no DELETE; `service_role` all.

## API (`app/reconciliation`)
| Method | Path | Notes |
|---|---|---|
| POST | `/api/reconciliation/runs` | 201 new version, 200 `unchanged`, 422 `nothing_to_reconcile` |
| GET | `/api/reconciliation/latest` | `{run|null, stale, eligible_observations, sources, summary, single_source, groups}`; groups are empty when stale or when no run exists |
| POST | `/api/reconciliation/groups/{group_id}/decisions` | `{run_id, action, chosen_discovery_ids?, label?, value?, expected_decision_id}` returns the group |
Both writers take `pg_advisory_xact_lock` on the user so version numbers and decision checks are serialized per user.

Decision validation: `accept` needs exactly one chosen claim of the group (for `agreement`/`unique` it defaults to the proposal); `keep_multiple` needs 2+ and only for `contradiction` or `variation`; `edit` needs label (<= 80) and value (<= 400) one line, no credentials (reuses review validation); `reject` and `defer` take no choice.

## Web
`/app/reconcile`: summary, stale banner, "Reconcile" button, groups ordered contradiction, variation, agreement, unique. A group card shows the plain-language reason, claims with checkbox, provider, basis, confidence and evidence in a details block, "not mentioned by" line, current decision, and actions Accept selected / Keep selected / Edit / Reject / Decide later. Linked from `/app/review`.

## Decisions (and why)
- Decisions are recorded, not promoted: the confirmed identity table belongs to spec 05 (5.1+). Promoting would risk silently confirming.
- Sources are extractions, not providers, because a user can import the same provider twice; independence is reported separately.
- Runs persist ids only so deletion cascades are complete and nothing deleted can reappear.

## Testing
- Unit: normalization, 0.6 boundary, negation, opposites, representative choice.
- Property (Hypothesis): order independence, idempotence, no loss or duplication, traceability, missing observations never contradict, proposed value verbatim, basis never upgraded, user-scoped inputs never mix (engine called per user), rejected excluded by the query.
- Integration (PostgreSQL + shim): RLS, composite FKs, trigger purge, versioning, stale run, stale decision, cross-user 404, deleted import cannot reappear, nothing in discoveries changes.
- Web: component tests, E2E.
