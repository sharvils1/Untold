# 09 Public identity and sharing (P1)

A user can turn a chosen part of their identity into a public page at `/u/{handle}`. Nothing is
public until they say so, and they can take it back at any moment. This spec builds on specs 05
(canonical identity and per-attribute `public` eligibility), 06 and 07 (cards), 08 (avatars) and
the privacy rules in `privacy.md`.

Out of scope: followers, connections, messaging, feeds, discovery or search of profiles, OG image
generation, account deletion.

## Vocabulary

- **Public profile**: one row per user holding the handle, the field choices, the chosen avatar and
  the chosen cards. It exists before publication (a claimed handle) and after unpublication.
- **Published**: `published_at` is set. Only a published profile can be read by anyone but its owner.
- **Public body**: the exact JSON a visitor receives. It is built only by the allowlist serializer.
- **Publishable attribute**: an identity attribute with `visibility = public`, status `confirmed` or
  `edited`, and support `authored` or `supported` (spec 05 `PUBLIC_ELIGIBLE_SUPPORT`).
- **Publishable card**: a card chosen by the owner whose every claim still points at a publishable
  attribute with the same label and value as the card copy.

## Requirements

### Handle

1. The user SHALL choose a unique handle of 3 to 24 characters from `a-z`, `0-9` and `_`. Handles are
   lowercase. Input with capitals is rejected, not silently changed.
2. A reserved handle (product, route and role names; list in migration 0012) SHALL be rejected, case
   insensitively. The database enforces this too.
3. A handle taken by another user SHALL be rejected with `handle_taken` (409). The owner keeps a
   claimed handle while the profile row exists, published or not.
4. A handle SHALL NOT change while the profile is published. The user unpublishes first. This keeps
   shared links from silently pointing at nothing or at someone else.
5. The public URL is `/u/{handle}`. No other identifier (user id, email) appears in any public URL.

### Publication and confirmation

6. A new profile SHALL be private. Claiming a handle does not publish anything.
7. Before publishing, the user SHALL see a preview of exactly what a visitor will receive: name,
   introduction, interests, attributes, cards and avatar, and what stays private.
8. Publishing SHALL require `confirm: true` and the `preview_hash` of the preview the user saw. If
   the content differs when the request arrives (the identity changed meanwhile), the request fails
   with `stale_preview` (409) and nothing changes.
9. Publishing SHALL NOT change the visibility of any attribute. Attributes become part of the page
   only when the user already marked them `public` (spec 05). The preview links to where that is done.
10. Updating a published profile (different cards, avatar or fields) uses the same confirmed flow.
11. A profile with nothing to show SHALL NOT be published (`nothing_to_publish`, 422).
12. Unpublishing SHALL take effect on the next request, with no cache delay. It keeps the handle and
    the saved choices. Publishing again requires a new confirmation.

### Field-level visibility

13. Display name, introduction and interests are private profile fields. Each is shown only if the
    user turned it on in the publication choices. The default is off.
14. Attributes are shown only if publishable at the time of the request, not at the time of
    publication. Making an attribute non-public, removing it, editing its text (spec 05 resets it to
    private), rejecting its source or deleting its source takes it off the page immediately.
15. An introduction that matches the sensitive-category filter SHALL be left out of the public body.

### Cards and avatar

16. The user SHALL choose up to 6 cards. Only publishable cards appear. A card with any claim that is
    no longer a publishable attribute, or whose wording changed, is hidden whole, never shown partly.
    Choosing a card that is not publishable is rejected with the attributes that block it.
17. A public card carries: lens, title, description, art choices, and per claim the category, label,
    value and kind. It SHALL NOT carry ids of attributes, evidence, provenance, AI origin, model
    names, revisions, hashes or timestamps.
18. The user SHALL explicitly choose the avatar to publish from their finished avatars. Selecting an
    avatar in the studio does not publish it. A deleted avatar disappears from the page at once.
19. Avatar bytes are served by the API from private storage for a published profile only. No public
    or signed storage URL exists. After unpublication the image returns 404.

### Reading

20. Anyone, signed in or not, SHALL be able to read a published profile at `/u/{handle}` and
    `GET /api/public/profiles/{handle}`. No private controls are rendered for visitors.
21. An unknown handle, an unpublished handle and an invalid handle SHALL give the same 404, so the
    API does not reveal that a handle is claimed.
22. Public responses SHALL never contain: raw submissions, discoveries, evidence, quotes, sources,
    provider names, drafts, rejected or removed attributes, private or connection-only attributes,
    email, user id, avatar generation details, usage or limits, storage paths.
23. The page SHALL be server-rendered with title and description built only from the public body.
    The page asks search engines not to index it (`noindex`) until the user group decides otherwise.

### Revisions and caching

24. Every change to the publication row SHALL increase its `revision` (database trigger).
25. Public API responses SHALL carry `Cache-Control: no-cache` with a strong `ETag` over the body, and
    answer `If-None-Match` with 304. Browsers and CDNs therefore revalidate on every request, so
    unpublication and visibility changes are never served stale. 404 responses are `no-store`.

### Deletion

26. Deleting a card removes it from the page at once (foreign key cascade). Deleting an avatar clears
    the avatar choice at once (foreign key `set null`).
27. `identity_erase()` SHALL also delete the public profile row, which unpublishes and releases the
    handle. Account deletion by the user is NOT implemented in the product. The database removes the
    profile when an auth user row is deleted (cascade), but no user-facing way to do that exists yet.

### Security

28. Public reads SHALL run as the database role `anon` through a function that returns only
    qualifying data. `anon` has no table privileges.
29. Owner endpoints derive the user from the verified token only. No request carries a user id.
30. Logs carry event names and ids, never profile content.

## Acceptance criteria

- Unpublished and unknown handles return the same 404 and no private data.
- Public allowlist: injected extra fields in the raw data never reach the body (property test).
- Unpublish, visibility downgrade, attribute removal, source rejection, card deletion and avatar
  deletion each remove the item on the next request (tests).
- Handle rules, reserved list parity between database and API, uniqueness and ownership (tests).
- ETag changes with content; 304 works; 404 after unpublish even with a matching ETag (tests).
- Responsive and accessible page (component tests, browser QA at 360, 768 and 1280 px).
- Full regression passes.
