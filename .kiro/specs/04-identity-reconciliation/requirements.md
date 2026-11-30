# 04 Identity reconciliation (P0)
## Goal
Combine what several AI sources said about the user into one set of proposals that keeps agreement, unique observations, differences and genuine contradictions visible, with provenance and uncertainty intact. The user decides. Nothing here becomes a confirmed identity attribute.

## Terms
- **Observation:** one eligible `discovery` (spec 05 first slice) with its extraction, provider, evidence, basis and confidence.
- **Source:** one extraction (`extraction_id`). Several sources may share a provider. **Independent providers** counts distinct providers only.
- **Run:** one versioned, immutable result of reconciling a user's observations at a moment in time.
- **Group:** observations that refer to the same canonical attribute. **Claim:** an observation inside a group.

## Requirements
### Inputs
1. Eligible observations SHALL be the caller's discoveries with status `proposed`, `confirmed` or `edited`. `rejected` discoveries SHALL NOT be reconciled and SHALL NOT be resurrected. Edited discoveries are compared by their current (user-edited) label and value; the original stays in the discovery.
2. Discoveries of deleted imports no longer exist (spec 03 task 3.8) and SHALL NOT appear in any run, group, claim or decision, including earlier runs and earlier decisions that referenced them.
3. Data of different users SHALL NEVER be mixed. Every query is owner-scoped and the database enforces it.
4. Incomplete extractions (missing chunks) MAY contribute observations. Their sources SHALL be flagged incomplete and SHALL NOT be reported as "not observed" for anything.

### Grouping and classification (deterministic, no LLM)
5. Two observations of the same category belong to one group when they share a normalized id (the id without its category prefix) or a normalized label. Grouping is the transitive closure of those links.
6. Observations whose labels name opposite sides of a defined opposite pair (see design) join one group only when one source states one side and a different source states the other.
7. Group kinds:
   - `unique`: observed by exactly one source. Never described as agreement.
   - `agreement`: two or more sources and every claim value is compatible.
   - `variation`: two or more sources whose values differ but are not incompatible (for example two different descriptions of the same interest). Both are kept.
   - `contradiction`: two or more sources whose values are materially incompatible: a negation of the same statement, or opposite sides of a defined pair.
8. A source that did not observe an attribute SHALL be reported as `not_observed_by` and SHALL NEVER cause a contradiction or change a group's kind.
9. No observation SHALL be dropped or duplicated: each eligible observation is a claim in exactly one group.
10. A proposed value exists only for `agreement` and `unique`, and SHALL be the verbatim label and value of one existing claim. For `contradiction` and `variation` the system SHALL NOT choose a value. No value is generated or merged by the system.
11. Every claim SHALL carry its discovery id, provider, extraction, basis, confidence and, on read, its evidence. Basis SHALL NOT be upgraded: a group is `explicit` only when all claims are, `inferred` only when all are, else `mixed`.
12. Confidence SHALL be shown, never used to filter or choose. `agreement` confidence = mean of claim confidences + 0.1 per additional independent provider, capped at 1. `unique` shows the claim's own confidence. Other kinds have no combined confidence.
13. Ambiguity SHALL be reported as named reasons: `low_confidence` (best claim below 0.5), `inferred_only`, `same_provider_only` (agreement without a second provider), `internal_difference` (one source gives incompatible values), `incomplete_source`.
14. Identical inputs in any order SHALL give identical groups, kinds, keys and fingerprints.

### Runs and versions
15. `POST /api/reconciliation/runs` SHALL create a new run with the next version number for that user when the inputs changed, and return the latest run unchanged (200) when its input fingerprint equals the live fingerprint. It SHALL return 422 `nothing_to_reconcile` when there are no eligible observations.
16. A run SHALL be immutable. Its groups and members are never edited.
17. A run is `stale` when the live input fingerprint differs from the run's. A stale run SHALL NOT be shown as current and SHALL NOT accept decisions (409 `stale_run`). The UI SHALL ask the user to reconcile again.
18. Runs SHALL NOT overwrite or alter discoveries, evidence, or earlier decisions.

### Decisions
19. Per group the user MAY: `accept` one claim (the proposed value for agreement and unique, a chosen claim otherwise), `edit` (their own label and value), `keep_multiple` (two or more claims of a contradiction or variation), `reject` the proposal, or `defer`.
20. Decisions SHALL be append-only. The current decision of a group is the newest one for the same group key **and** the same group fingerprint. When a group's content changes in a later run, an older decision no longer applies; the group is shown undecided with a note that an earlier decision is outdated.
21. A decision request SHALL name the run and the decision the client last saw (`expected_decision_id`, or null). It SHALL fail with 409 `stale_run` or 409 `decision_changed` rather than overwrite something newer.
22. A decision SHALL NOT create or change a confirmed identity attribute (spec 05 owns that), a discovery status or any visibility. Everything remains `private`.
23. Deleting a discovery SHALL remove every reconciliation group, member and decision that references it, at the database level.

### Experience
24. With one source only, every group is `unique` and the UI SHALL say a second perspective is needed for agreement.
25. The UI SHALL explain in plain language why a group agrees, differs or conflicts, list each source's claim with provider, basis, confidence and evidence, and show who did not mention it as "not mentioned", not as disagreement.
26. Every control SHALL work and be keyboard operable. Layout SHALL not overflow at 360 px.

## Acceptance criteria
- Property tests: order independence, idempotence, no loss, traceability, missing never contradicts, proposed values verbatim, basis never upgraded, rejected excluded.
- Integration: owner-only RLS, append-only decisions, versioning, stale-run and stale-decision refusals, cross-user isolation, deleted import purges runs and decisions, and cannot reappear in the next run.
- E2E: two sources reconciled, each decision kind, reload persists, staleness after a rejection.
- Evidence document states that only test-authored sources were reconciled; no real multi-provider reconciliation has been verified.
