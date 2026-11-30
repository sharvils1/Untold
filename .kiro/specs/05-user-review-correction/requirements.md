# 05 User review and correction (P0)

## Goal
The user is the authority. They go through the draft, confirm, edit, reject or set visibility, and see the evidence behind each claim.

## Requirements
1. The system SHALL present draft groups sorted: contradictions, consensus, unique.
2. For each group the user SHALL be able to: **confirm**, **edit** (label/value), **reject**, and set **visibility** (`private|connections|public`).
3. WHEN a group is a contradiction THEN the user SHALL choose one claim, edit a merged statement, keep both as separate attributes, or reject all. The system SHALL record the choice.
4. The user SHALL be able to open evidence (provider, kind, text) for any attribute. Evidence is owner-only.
5. The user SHALL be able to add a custom attribute (category `custom` or any allowed category) with `status: confirmed`.
6. WHEN the user edits an attribute THEN status SHALL become `edited` and the original SHALL be kept in history.
7. Rejected attributes SHALL stay in review history and be restorable, and SHALL never appear in cards or profiles.
8. The confirmed **Identity** (user-approved attributes) SHALL be stored separately from the draft; rebuilding the draft SHALL NOT overwrite it.
9. The user SHALL be able to delete any attribute and wipe the whole identity.
10. Setting visibility to `public` SHALL require an explicit confirmation naming the attribute.
11. Review actions SHALL award XP via spec 12 hooks only when the action is a real state change.

## Acceptance criteria
- Every control listed works end to end with persistence across reload.
- Public visibility cannot be set without the confirmation step.
- A rejected attribute is absent from card and public profile data (tested).
