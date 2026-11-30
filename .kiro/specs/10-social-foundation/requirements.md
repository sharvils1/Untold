# 10 Social graph and Circles (P2)

Identity-first, small. People are found through what they chose to publish (spec 09). Builds on
specs 05 (attribute `public` eligibility) and 09 (published profiles). Out of scope, and no control
for any of them is rendered: direct messaging, comments, feeds or any ranking by an algorithm,
autonomous agents, AI or hidden compatibility scores, matching on private data, follower counts or
popularity numbers, account deletion.

## Vocabulary

- **Person**: someone with a published public profile. Every social screen shows a person only by
  public handle, display name (if they chose to show it) and avatar (if published). Never by user id.
- **Published**: spec 09 `published_at` is set. An unpublished user is invisible to every social
  surface; their relationships and memberships are kept but hidden until they publish again.
- **Relation**: one of follow (one way), connection (two way, needs acceptance), block (one way).

## Requirements

### Discovery

1. A signed-in user SHALL be able to browse published profiles at `/app/discover`. Each entry shows
   the public avatar, the display name or handle, the public introduction if shown, up to 3 chosen
   public cards, why it appears, and a link to `/u/{handle}`.
2. Matching SHALL use only (a) the other person's published public body and (b) the viewer's own
   attributes marked `public` and the viewer's interests only if their profile shows interests. It
   SHALL NOT use private or connections-only attributes, evidence, extraction data, inferences,
   cards the other person did not choose, or any score. A shared statement means the same category
   and the same label after lowercasing and collapsing whitespace.
3. Every entry SHALL say why it appears in plain words: "You both: Folklore (interest)", "You both
   chose the interest Music", or "Recently published". Order is: number of shared items (shown),
   then newest publication, then handle. The count is the only number shown.
4. Discovery SHALL exclude the viewer, unpublished profiles, and anyone blocked in either direction.
5. With no public attributes of their own, the viewer still sees recent profiles, with an honest
   note on how to get better matches. With no published profiles at all, the page says so.

### Following

6. A user with a published profile SHALL be able to follow and unfollow a person. Following needs no
   approval, is one way, and creates one notification (never on repeat). It is idempotent.
7. A user without a published profile SHALL NOT follow, connect or join (`profile_required`), so
   the other side always sees a handle they can open.
8. Lists: following and followers, each showing only published people.

### Connections

9. A user SHALL send a connection request to a person, who accepts or declines. Exactly one row exists
   per pair, so there is never a second or contradictory state.
10. States: none, pending (with a direction), accepted, declined. Transitions: request creates
    pending; the addressee accepts or declines; the requester cancels a pending request; either side
    removes an accepted connection. If both people request each other, the second request accepts.
11. After a decline, a new request between the same pair is refused for 7 days (`cooldown`), so a
    declined person cannot be pestered.
12. Connections currently unlock nothing beyond what is public. Connection-only attribute visibility
    (spec 11 requirement 3) stays deferred: no code path shows a `connections` attribute to anyone.
    The UI says so where it matters.

### Blocking

13. A user SHALL block and unblock a person. Blocking, in one transaction, removes follows in both
    directions, any connection, their pending circle requests to each other's circles, and the
    notifications between them.
14. While a block exists in either direction: no follow, request, join or notification between the
    pair, and neither appears in the other's discovery, lists or circle directory.
15. The blocked person SHALL NOT be told. Their attempts answer exactly as for an unknown handle
    (`not_found`). The public page `/u/{handle}` stays public to everyone, signed in or not: it
    cannot be hidden from one visitor without breaking the public contract of spec 09.
16. The block list shows the handle if the person is published, otherwise a neutral entry that can
    still be unblocked.

### Circles

17. A user with a published profile SHALL create a Circle: name 3 to 48 characters, description up to
    240, visibility `public` or `private`. At most 5 owned Circles per user, at most 200 members.
    Name and description are checked by the sensitive-category filter (health, sexuality, religion,
    politics, ethnicity, immigration, precise location are not supported topics) because membership
    would otherwise disclose them.
18. Public Circle: listed in Circle discovery to signed-in users, members list visible to signed-in
    users, anyone with a published profile joins at once. The join screen says the handle will be
    listed. Private Circle: not listed; reached only by its link (an unguessable id); joining is a
    request that an owner or moderator approves or denies; the members list is for members only.
    A denied request cannot be repeated for 7 days.
19. Roles: `owner` (exactly one, the creator), `moderator` (at most 5), `member`. The owner edits and
    deletes the Circle, appoints and removes moderators, removes anyone. Moderators answer join
    requests and remove plain members. Members leave. The owner cannot leave; they delete the Circle.
20. Removing a member can also ban them: a banned person cannot join or request again. There is no
    unban in the first release (stated limitation).
21. Blocks apply between a person and a Circle's owner: no join, request or listing in either direction.
22. Member lists show only published people. A member who unpublished appears as "Someone who took
    their page down", with no handle.

### Notifications

23. In-app only, no email or push. Kinds: `new_follower`, `connection_request`,
    `connection_accepted`, `circle_join_request` (to the owner and moderators),
    `circle_request_approved`. Each names the actor by public handle only. A repeat of the same
    unread notification is not created. A user can list them and mark one or all as read. Declines,
    denials, removals, bans, blocks and unfollows never notify.

### Abuse prevention

24. Every write and discovery read is rate limited per user in the database (table
    `social_limits`, editable only by the service role): follow 30/hour, connection request
    10/hour, respond 60/hour, block 20/hour, create Circle 3/hour, join 20/hour, moderation
    60/hour, discovery 120/hour, plus daily ceilings. Over the limit answers 429 `rate_limited`
    with `Retry-After`. Limits count completed actions and discovery reads; a refused attempt (unknown
    handle, blocked) rolls back with its transaction and does not use up the budget.
25. Social state changes are made only through database functions that check the actor, the target,
    blocks, publication, caps and rate limits. The API roles have no table privileges on the social
    tables, so the Supabase data API cannot be used to bypass those checks.

### Privacy and deletion

26. Responses never contain user ids, emails, evidence, or any attribute that is not public in the
    other person's published profile. Responses use named-field serializers.
27. `identity_erase()` also deletes the user's follows, connections, notifications, Circle
    memberships, requests, and the Circles they own. It keeps their blocks and rate-limit events so
    that erasing cannot be used to undo a block or reset limits. Account deletion is NOT implemented;
    database cascades remove everything if an auth user row is deleted.

## Acceptance criteria

- Every state transition above tested, including the illegal ones and idempotent repeats.
- Cross-user access: nobody can answer someone else's request, edit someone else's Circle or read a
  private Circle's members.
- Blocked pairs have no discovery, no relation, no notification, and learn nothing from the answers.
- Private data never reaches discovery (test with private, connections and unpublished data).
- Rate limits trigger and recover.
- Responsive, accessible Discover, People and Circles pages with no control for messaging or feeds.
- Full regression passes.
