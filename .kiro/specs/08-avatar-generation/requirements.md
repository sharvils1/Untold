# 08 Avatar generation (P2): reconciled with spec 07
## Status
**The generation pipeline is implemented once, in spec 07 (`services/api/app/imagegen`, migrations 0010 and 0011).** This spec no longer describes a second pipeline. Do not add one. What this spec still owns is the small set of items that spec 07 deliberately does not do.

## Where the original 08 requirements went
| Original requirement | Outcome |
|---|---|
| 1. Style preset and up to 5 attributes that inform the avatar | **Superseded by spec 07 requirements 16 to 18 and 23.** Avatars are built from closed choices (mode, archetype, palette, motif, mood) and use no identity text at all. This is a privacy decision (private attributes never reach image generation). It is not reopened here. |
| 2. Reuse disclosure, confirmation, rate limits, error handling | **Done in spec 07** (requirements 19 to 27, hash-bound preview, server-controlled limits). |
| 3. Preview up to 3 candidates, select one or discard all | **Replaced.** One generation per request, 12 stored avatars, the user selects one and can regenerate or delete any (spec 07 requirement 29). Each generation counts toward the limits. |
| 4. Selected avatar replaces the previous one and the old object is deleted | **Replaced.** Selection is exclusive and keeps the others as private drafts until the user deletes them. Deleting removes the object first, then the row (requirements 28 to 30). |
| 5. Deterministic initials avatar when none exists, not labelled generated | **Open. This spec owns it** (below). |
| 6. No likeness of a real person, no photo upload | **Changed by the product decision for spec 07**: an optional photo stylisation exists, only with explicit, versioned consent, never stored. Archetype and abstract modes do not depict a real person. |
| 7. Public only on publish (spec 09) | **Still true and still open.** Spec 07 avatars are private. Publishing one is spec 09 and 11 work built on the allowlist serializer. |

## Requirements still owned by this spec
1. WHEN a user has no selected avatar THEN every place that shows an avatar SHALL show a deterministic initials avatar derived from the display name. It SHALL be drawn locally, make no provider call, and SHALL NOT be labelled or described as generated.
2. Initials derivation SHALL handle empty names, one name, several names, emoji and non-Latin scripts without throwing, and SHALL never show an email address.
3. The studio avatar page and spec 09 profile SHALL read the selected avatar through `GET /api/avatars` (`selected_id`). No second table or column records an avatar choice.
4. A selected avatar SHALL be shown to other users only after an explicit publish step (spec 09), built from the allowlist serializer at publish time. The image object stays in the private bucket until then; publishing copies it to a public location and unpublishing removes the copy.

## Acceptance criteria
- Initials avatar renders for empty, single, multi-word, emoji and non-Latin names with no network call.
- No code path outside `app/imagegen` generates an avatar or calls an image provider.
- A test asserts spec 08 adds no migration, table or route that duplicates spec 07.

## Out of scope
Everything spec 07 owns: provider adapter, prompt, limits, storage, lifecycle, consent.
