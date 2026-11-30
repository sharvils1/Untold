# 09 Public identity profiles (P1)

## Requirements
1. The user SHALL choose a unique `handle` (3-24 chars, `[a-z0-9_]`, not reserved) before publishing.
2. WHEN the user publishes THEN the system SHALL show exactly which attributes, card and avatar will become visible and require confirmation.
3. A public profile at `/u/{handle}` SHALL show only attributes with `visibility = public` and status `confirmed|edited`, the selected public card, and the avatar if published.
4. Evidence, raw submissions, drafts, rejected attributes, email and user id SHALL never appear in public responses.
5. The user SHALL be able to unpublish at any time; `/u/{handle}` then returns 404 immediately.
6. Public pages SHALL be server-rendered with Open Graph metadata built only from public data.
7. Changing an attribute from public to another visibility SHALL remove it from the public profile immediately.
8. Unauthenticated visitors SHALL view public profiles; no private controls are rendered for them.

## Acceptance criteria
- Property: public response contains no non-public attribute (spec 11 serializer).
- Unpublish and visibility downgrade take effect on next request (tested).
- Handle uniqueness and reserved-word rules tested.
