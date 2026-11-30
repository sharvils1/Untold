# 06 Identity card generation (P1)

## Goal
A shareable card generated from the user's confirmed identity. Layout and text are deterministic; artwork comes from spec 07.

## Requirements
1. The system SHALL render a card from confirmed attributes only (status `confirmed` or `edited`).
2. The user SHALL choose which attributes appear (max 8) and the card SHALL show only those.
3. The card SHALL include: display name or handle, archetype (if chosen), up to 8 attributes, level badge, and artwork if available.
4. The card SHALL render without artwork (themed gradient fallback) when none exists or generation failed.
5. The card SHALL be exportable as PNG (client-side from SVG) and viewable at a stable URL once published (spec 09).
6. Cards SHALL be dynamic: when the underlying attributes change, the card updates; each render stores a `card_version`.
7. A card SHALL never show an attribute whose visibility is stricter than the card's audience. Private preview to owner is allowed; shared/public render uses the allowlist serializer.
8. Text SHALL wrap/truncate without overflow for the maximum field lengths.

## Acceptance criteria
- Snapshot tests for 3 sample identities including max-length text.
- Property test: rendered text contains only selected attributes' labels.
- Shared-view test proves private attributes are absent from the SVG source.
