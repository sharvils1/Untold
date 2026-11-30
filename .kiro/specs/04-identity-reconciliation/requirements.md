# 04 Identity reconciliation (P0)

## Goal
Merge 1..n provider submissions into one draft that preserves agreement, unique observations, and real disagreements.

## Requirements
1. The system SHALL group attributes across submissions by `category` + normalized `label` (same `id`).
2. WHEN an attribute appears in 2+ providers with compatible values THEN it SHALL be `consensus`, with combined evidence and a `providers` list.
3. WHEN an attribute appears in exactly one provider THEN it SHALL be `unique`, labelled with that provider.
4. WHEN providers give conflicting values for the same `id`, or opposing attributes within a defined opposite pair (e.g. `introvert`/`extrovert`) THEN the result SHALL be a `contradiction` holding all competing claims. The system SHALL NOT pick a winner.
5. Value compatibility SHALL be decided by deterministic rules (normalized equality or token-overlap ≥ 0.6). No LLM is used in reconciliation.
6. Reconciliation SHALL be deterministic: same inputs in any order yield the same output.
7. No input attribute SHALL be dropped; each appears in exactly one output group.
8. All drafted attributes SHALL start `proposed` and `private`.
9. WHEN only one provider has submitted THEN every attribute SHALL be `unique` and the UI SHALL say consensus needs a second perspective.
10. Reconciliation SHALL re-run when a submission is added, replaced or deleted, without discarding existing user decisions for unchanged attribute ids.

## Acceptance criteria
- Property tests (order independence, idempotence, no loss, traceability) pass.
- A fixture with known consensus, unique and contradiction cases yields the expected groups.
