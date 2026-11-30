# 08 Design
Single source of truth for generation: `.kiro/specs/07-openai-image-generation/` (code: `services/api/app/imagegen`, `apps/web/src/components/studio/AvatarStudio.tsx`). This design adds only:
- `apps/web/src/components/identity/InitialsAvatar.tsx` (or `packages/ui`): a pure SVG/CSS component. Input: display name. Output: up to two grapheme-safe initials on a colour chosen by hashing the name into the existing palette tokens. No network, no randomness, no clock. It sets `role="img"` and an `aria-label` of "Avatar for <name>" (never "generated").
- A shared `Avatar` wrapper that renders the selected generated picture through `/app/studio/avatars/{id}/image` when `selected_id` exists and the initials component otherwise.
- Publishing (spec 09, 11): a later, explicit step that uses the allowlist serializer. Not designed here.

## Testing
- Unit: initials for empty, whitespace, one name, many names, emoji, combining marks, right-to-left and CJK names; never an email; stable for the same input.
- Component: wrapper chooses the picture or initials; no provider call in either case.
- Guard test: no second avatar table, migration or route exists outside spec 07.
