# 06 Design

- `packages/card-renderer`: `renderCard(cardData, {audience}) -> SVG string` (pure, no DOM), plus a React `<IdentityCard>` wrapper. Fonts embedded or system-safe to keep PNG export consistent.
- `cardData` is built by the API: `GET /api/cards/{id}` (owner) and public `GET /api/public/cards/{id}` (allowlist serializer from spec 11).
- Data (`0006_cards.sql`): `cards(id, user_id, selected_attribute_ids uuid[], archetype_attribute_id, artwork_asset_id null, card_version int, created_at)`.
- API: `POST /api/cards`, `PATCH /api/cards/{id}` (selection, max 8, only confirmed/edited attributes owned by caller), `GET /api/cards`.
- Text fitting: character-budget wrapping (no DOM measure) so server and client match.
- PNG export: `<canvas>` rasterization in the browser; no server rendering dependency.

## Testing
- Unit: wrap/truncate at max lengths; fallback background.
- Snapshot: 3 identities.
- Property: selected set ⊆ confirmed attributes; rendered labels ⊆ selected labels; SVG output is well-formed XML for arbitrary label text (escaping).
- Integration: selecting a rejected or foreign attribute → 422/404.
