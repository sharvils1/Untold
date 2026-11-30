# 09 Design

- Data (`0009_publication.sql`): `profiles.published_at timestamptz null`, `profiles.public_card_id uuid null`, `reserved_handles` seeded in `database/seeds`.
- API: `PUT /api/profile/handle`, `GET /api/profile/publish-preview`, `POST /api/profile/publish {confirm: true}`, `POST /api/profile/unpublish`, public `GET /api/public/profiles/{handle}`.
- The public endpoint calls `privacy.public_view(identity)` only (spec 11). No ad-hoc field selection.
- Web: `/u/[handle]` Server Component, `generateMetadata` from the public view; `/app/publish` flow.
- Caching: `Cache-Control: no-store` on the public API response for the hackathon so unpublish is immediate; revisit later.

## Testing
- Unit: handle validation and reserved words.
- Property: (shared with 11) public view invariants over random identities.
- Integration: publish → visible; downgrade → gone; unpublish → 404; non-owner publish → 401/404.
- E2E: publish and view as logged-out visitor.
