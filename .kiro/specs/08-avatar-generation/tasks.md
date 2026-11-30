# 08 Tasks
- [x] 8.0 Reconcile with spec 07: generation, storage, limits, consent and the picker UI are implemented once in spec 07. This spec is reduced to the open items below. Tests: none (document).
- [ ] 8.1 Initials avatar component and the shared `Avatar` wrapper (picture when selected, initials otherwise). Tests: unit (names), component.
- [ ] 8.2 Guard test that nothing outside `app/imagegen` generates an avatar or adds a duplicate avatar table or route. Tests: unit.
## Moved or dropped
- Original 8.1 (presets and prompt builder): done as spec 07 `imagegen/prompt.py` with closed choices.
- Original 8.2 (migration and select/delete endpoints): done as migrations 0010 and 0011 and `/api/avatars`.
- Original 8.4 (`AvatarPicker`): done as spec 07 `AvatarStudio`.
## Open (not part of this spec)
- Publishing an avatar: specs 09 and 11.
