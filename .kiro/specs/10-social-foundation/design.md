# 10 Design

## Data (`database/migrations/0013_social.sql`)

The draft name `0010_social.sql` is taken. Ten tables, all with RLS enabled, no policies, and no
privileges for `anon` or `authenticated`: `follows`, `connections`, `blocks`, `notifications`,
`circles`, `circle_members`, `circle_requests`, `circle_bans`, `social_events`, `social_limits`.

- `follows(follower_id, followee_id)`: primary key on the pair, no self follow.
- `connections(id, user_a, user_b, requester_id, status, responded_at)`: one row per pair
  (`user_a < user_b`, unique), status `pending | accepted | declined`. A check ties `responded_at` to
  non-pending status.
- `blocks(id, blocker_id, blocked_id)`: unique pair, no self block.
- Guard triggers on `follows` and `connections` refuse a row between blocked users, even for the
  service role.
- `circle_members` has a unique partial index so a Circle has exactly one owner.
- `notifications` has a partial unique index on unread `(user, kind, actor, ref)` for dedup.

## Why functions and not table access

Each action touches two users (it needs the target's user id from a handle, a notification for
someone else, a block check on both directions). Granting table DML would let a signed-in user call the
Supabase data API and skip every check. So every action and read is a `SECURITY DEFINER` function
(`search_path = ''`) that derives the actor from `auth.uid()`, resolves handles internally, and
returns `jsonb` that the API passes through an allowlist serializer. The functions are granted to
`authenticated` only. Internal helpers (`social_hit`, `social_target`, `social_notify`,
`social_person`, `social_blocked`, `social_fail`) are granted to nobody.

Errors are raised as `P0001` with the code as the message (`not_found`, `rate_limited`, ...). The API
maps the code to a typed HTTP error. Unknown, unpublished and blocked targets all raise `not_found`.

## Functions

| Function | Purpose |
|---|---|
| `social_discover(limit, offset)` | entries from published profiles, with shared items and relation |
| `social_follow(handle)`, `social_unfollow(handle)` | |
| `social_connect(handle)`, `social_connection_respond(id, accept)`, `social_connection_end(id)` | |
| `social_block(handle)`, `social_unblock(id)` | |
| `social_people(kind)` | following, followers, connections, requests_in, requests_out, blocked |
| `social_notifications(limit)`, `social_notifications_read(ids)` | |
| `social_circle_create/update/delete`, `join`, `leave`, `request_respond`, `member_remove`, `member_role` | |
| `social_circle_get(id)`, `social_circles_discover(limit, offset)`, `social_circles_mine()` | |

## Matching

Viewer keys: `category|normalized label` of `public_profile_attributes(viewer)` (the same function that
decides spec 09 publishability) and the viewer's interests if their publication row has
`show_interests`. Candidate data comes from `public_profile_view(handle)` only, so discovery can never
show more than the public page. The ordering count is computed with the same functions.

## API (`services/api/app/social/`)

`routes.py` (thin), `service.py` (calls the functions, maps errors, applies the sensitive filter to
Circle text), `schemas.py`, `serializer.py` (named-field copy of function output, reusing the spec 09
card serializer). Routes: `/api/discover`, `/api/follows/{handle}`, `/api/connections`,
`/api/connections/{id}/accept|decline`, `DELETE /api/connections/{id}`, `/api/blocks`,
`/api/people/{kind}`, `/api/notifications`, `/api/circles` family.

## Web (`apps/web`)

`/app/discover`, `/app/people` (notices, requests, connections, following, followers, blocked),
`/app/circles`, `/app/circles/[id]`. Navigation gains Discover, Circles and People. The public profile
page keeps no controls.

## Verification limits

Local PostgreSQL with a Supabase shim, locally signed JWTs. Real Supabase RLS and roles, and any
provider, are not verified. Rate limits are per user, not per IP.

## Testing

- Integration (real PostgreSQL): all transitions, cross-user access, blocks, discovery privacy,
  circle roles and permissions, limits, erase.
- Unit and property: serializer allowlist over hostile function output.
- Web: component tests; browser QA with two users at 360, 768 and 1280 px.
