# 11 Privacy and permissions (P0 core, extended later)

## Requirements
1. The system SHALL provide one allowlist serializer `public_view(identity, relation)` used by every non-owner response (profiles, cards, discovery).
2. `relation` SHALL be one of `self`, `connection`, `public`. Visibility allowed: `self` → all non-rejected plus evidence; `connection` → `connections` and `public`; `public` → `public` only.
3. Evidence, raw submissions, rejected attributes, drafts, email and `user_id` SHALL never be returned for relation ≠ `self`.
4. Postgres RLS SHALL restrict every user-data table to its owner (and to documented read paths for public data).
5. Every owner-data endpoint SHALL return 404 (not 403) for another user's resources.
6. The user SHALL export all their data (JSON) and delete their account and all data, including storage objects.
7. Logging SHALL exclude identity content (privacy.md rule 9); a test SHALL assert extraction endpoints log no request bodies.
8. The CI/hook checks SHALL fail if a public route imports repositories directly instead of `public_view`.

## Acceptance criteria
- Property tests from `testing.md` pass.
- Cross-user access tests exist for every owner endpoint.
- Export and delete work and are verified by counting rows and storage objects after deletion.
