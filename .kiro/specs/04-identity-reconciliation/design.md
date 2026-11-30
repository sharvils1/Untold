# 04 Design

## Types
```
DraftGroup { group_id, kind: consensus|unique|contradiction, category, label,
             claims: Claim[] }           # Claim = {provider, value, confidence, evidence[]}
IdentityDraft { user_id, groups: DraftGroup[], provider_set, built_at }
```

## Algorithm (`app/reconciliation/service.py`, pure functions)
1. Flatten attributes → `(id, provider, claim)`; sort by `(id, provider)` for determinism.
2. Group by `id`. One provider → `unique`. Several → cluster claims by value compatibility; one cluster → `consensus`; more than one → `contradiction`.
3. Opposite pairs: a small table in `opposites.py` (`introvert↔extrovert`, `planner↔spontaneous`, …). Attributes of one provider matching one side and another provider the other side form a `contradiction` group keyed by the pair.
4. Confidence for consensus = mean of claim confidences, plus 0.1 per extra agreeing provider, capped at 1. Display only, never used to filter.
5. Persist draft in `identity_drafts` (jsonb). Decisions live in spec 05's table keyed by `group_id`; `group_id` = hash of the group's attribute id(s) so decisions survive rebuilds.

## Decisions
- No LLM in reconciliation: reproducible, testable, cheap, and no extra data leaves the system.
- Contradictions are a feature: they feed the review UI and quests ("resolve a contradiction").

## Testing
- Property (Hypothesis, strategies from spec 02): permutation of submissions → equal drafts; `reconcile(reconcile_inputs)` stable; count of input claims == count of output claims; every output claim exists in an input.
- Unit: fixture with consensus/unique/contradiction; opposite pairs; token-overlap boundary at 0.6.
- Integration: rebuild after replace keeps decisions for unchanged group ids.
