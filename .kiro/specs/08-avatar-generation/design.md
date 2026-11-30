# 08 Design

- Extends `app/imagegen` with `purpose: "avatar" | "card_art"` and avatar style presets (`spirit_portrait`, `mask`, `sigil`).
- Data: `profiles.avatar_asset_id uuid null references generated_assets(id)` (migration `0008`).
- API: `POST /api/avatar/candidates` (uses preview/generate flow), `POST /api/avatar/select {asset_id}`, `DELETE /api/avatar`.
- Candidates stay in the private bucket; on select, others are deleted.
- Web: `AvatarPicker` using `packages/ui`; initials fallback component.

## Testing
- Unit: initials derivation (unicode names, empty), style presets.
- Property: the avatar prompt never contains likeness requests for real people or any attribute not selected.
- Integration (fake client): candidates, select, replace removes old asset, foreign asset id → 404.
