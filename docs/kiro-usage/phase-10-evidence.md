# Spec 10 evidence: social graph and Circles

Everything below ran on a local stack: throwaway PostgreSQL with a Supabase **shim** (not Supabase), locally signed JWTs and a Supabase Auth test double. No AI provider is involved in this spec and no real Supabase project was used.

## Privacy guarantees (each has a test)

- **Only published pages are discoverable.** Discovery reads other people through `public_profile_view()` (the spec 09 function) and nothing else. It shows avatar flag, display name only if chosen, introduction only if chosen, at most 3 cards the person chose, and shared items.
- **Matching is explicit.** The viewer's side uses only attributes the viewer marked `public` and interests only if the viewer's page shows interests. Private, `connections`-only and unpublished data are never compared or shown. There is no score; the only number is the count of shared items, which is shown.
- **User ids never leave the database.** People are addressed by public handle; relationships by opaque row ids. Response models are named-field allowlists and a test scans responses for ids, evidence markers and emails.
- **No data API bypass.** The social tables have RLS enabled, no policies, and no privilege for `anon` or `authenticated`. Every action and read is a `SECURITY DEFINER` function that derives the actor from `auth.uid()`. Internal helpers (rate limit, notify, target resolution) are executable by nobody, and a test proves the API roles cannot call them.
- **Blocks.** Blocking removes follows both ways, any connection, pending Circle requests between the pair, and notifications between them, in one transaction. A blocked person's attempts return exactly what an unknown handle returns, and they are not told. Guard triggers refuse a follow or connection between blocked users even for the service role. Blocked pairs are absent from each other's discovery, lists and Circle directory.
- **No contradictory states.** One connection row per pair (`user_a < user_b`, unique); crossing requests accept each other; a decline starts a 7 day cooldown; follows are independent of connections.
- **Circles.** Exactly one owner (unique partial index), at most 5 moderators, 200 members, 5 owned Circles per user. Private Circles are unlisted, show only name and description to a link holder, and show members only to members. Moderators cannot remove moderators or the owner. Bans stop re-joining. Circle text goes through the sensitive-category filter.
- **Rate limits** are enforced in the database per user (`social_limits`, service role edits). They trigger with 429 and `Retry-After` and recover after the window. Failed attempts roll back with their transaction and do not use the budget (stated in the spec).
- **Erase.** `identity_erase()` removes follows, connections, notifications, memberships, requests, and owned Circles, and keeps blocks and rate-limit events so erasing cannot undo a block or reset limits.
- **No messaging, feeds, comments, scores or follower counts** exist in the API or UI (UI tests assert no such control).
- **Connections unlock nothing yet.** Connection-only attribute visibility (spec 11 requirement 3) is deferred on purpose; no code path shows a `connections` attribute to anyone.

## Migration

`database/migrations/0013_social.sql` (draft name `0010_social.sql` was taken). Ten tables, 22 callable functions, 12 internal helpers, 2 guard triggers, replacement of `identity_erase()`. Re-runnable (applied again by the test template).

A real bug found by the integration tests and fixed before commit: `NOT IN` over a NULL role let a non-member with a pending request approve join requests on a private Circle.

## Results

| Suite | Result |
|---|---|
| API (`uv run pytest -q`) | 1235 passed, 5 skipped (1182 before this spec; 53 new: 49 integration in `test_social.py`, 4 unit) |
| `ruff check`, `ruff format --check` | clean |
| Web (`pnpm test`) | web 299 passed, 1 skipped; card-renderer 37; ui 44 |
| `pnpm typecheck`, `pnpm lint`, `prettier --check`, `pnpm build` | clean |
| Browser (`pnpm exec playwright test`, Edge) | 28 passed, including `social.spec.ts` |

`tests/e2e/social.spec.ts` drives two signed-in people in two browser contexts: empty states, discovery with a visible reason and no private text in the page, follow, connect, accept, notices, public and private Circles with approval and moderation, block with its effects on the other person's screens, and unblock. At 360, 768 and 1280 px it checks no horizontal overflow, named controls of at least 40 px, one `h1` and one `main`, alt text, labelled inputs, and a visible focus ring. Screenshots: `screenshots/spec-10-qa/`.

Defect found by the browser run and fixed: eight navigation items overflowed at 768 px by 166 px, so the shared navigation now switches to the menu button below 1024 px and "The mirror" is dropped from the signed-in list (the logo links home).

## Not verified, and remaining launch blockers

- **Real Supabase.** Roles, RLS with the real `authenticator` setup, and the `anon` and `authenticated` execute grants on 22 functions have run only on the shim. The API database role must be able to switch to `authenticated` (and `anon` for spec 09). Not done on a real project.
- **Rate limits are per user, not per IP or per device.** Account creation is not limited here, so a determined abuser with many accounts is not stopped. No CAPTCHA, no email verification gate, no automated moderation, no report button.
- **Moderation is minimal.** No reporting, no unban, no ownership transfer, no audit log, no content review of Circle names beyond the keyword filter.
- **Discovery cost.** The function reads every published profile per call (limit 30 per page). Fine for a hackathon, needs an index or materialised summary before real traffic.
- **A blocked person can still open the other's public page** (it is public by design and cannot be hidden from one visitor).
- **Soft 404 inside the app.** `notFound()` pages under `/app` stream with HTTP 200 because of the root loading boundary (public pages are protected by the proxy; app pages are private so only the status code is affected).
- **Account deletion is not implemented.** There is no `DELETE /api/me`. Identity erase is not account deletion. Database cascades remove social data when an auth user row is deleted, but no user flow reaches them.
- Notifications are in-app only and have no real-time push; the unread count is shown on the People page only.
- Safari, Firefox, screen readers and real devices were not tested.
