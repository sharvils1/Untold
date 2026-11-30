# 08 Avatar generation (P2)

## Goal
A user-chosen avatar generated from confirmed identity traits, reusing the spec 07 pipeline.

## Requirements
1. The user SHALL choose an avatar style preset and which attributes inform it (max 5).
2. The system SHALL reuse spec 07 disclosure, confirmation, rate limits and error handling.
3. The user SHALL preview up to 3 generated candidates (each counts toward rate limits) and select one or discard all.
4. The selected avatar SHALL be stored as the user's avatar asset; the previous one SHALL be deleted from storage.
5. WHEN no avatar exists THEN the system SHALL show a deterministic initials avatar (not labelled as generated).
6. The avatar SHALL NOT attempt to depict a real person's likeness; no photo upload is used in this spec.
7. The avatar becomes public only when the user publishes it (spec 09).

## Acceptance criteria
- Select and replace flows work with persistence; old asset is removed from storage.
- Initials fallback renders without any OpenAI call.
