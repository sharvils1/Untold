"""Social graph and Circles on real PostgreSQL (Supabase shim) with locally signed JWTs (spec 10).
Every statement is TEST-AUTHORED. NOT real Supabase."""

import json
import uuid

import psycopg
import pytest
from apiutil import add_user
from test_cards_api import made, rich  # noqa: F401
from test_identity_api import A, B, author, count, get, h, post, stack, two_sources  # noqa: F401
from test_public_profiles import ME, choices, go_public, make_public, publish  # noqa: F401

C = uuid.UUID("10000000-0000-4000-8000-0000000000c3")
D = uuid.UUID("10000000-0000-4000-8000-0000000000d4")
PRIVATE = ("Evidence for", "extraction", "provenance", "user_id", "attribute_id", "@example.com")


def delete(s, path, uid=A):
    return s.client.delete(path, headers=h(uid))


def patch(s, path, body, uid=A):
    return s.client.patch(path, json=body, headers=h(uid))


def person(s, uid, handle, name=None, interests=None, show_interests=False, published=True):
    """A user with a published page, set up directly (spec 09 is tested elsewhere)."""
    s.admin.execute("update public.profiles set display_name = %s, interests = %s where user_id = %s",
                    [name, interests or [], uid])  # fmt: skip
    s.admin.execute(
        "insert into public.public_profiles (user_id, handle, published_at, show_display_name,"
        " show_interests) values (%s, %s, case when %s then now() end, %s, %s)",
        [uid, handle, published, name is not None, show_interests],
    )


def people(s, kind, uid=A):
    r = get(s, f"/api/people/{kind}", uid)
    assert r.status_code == 200, r.text
    return r.json()


def handles(items):
    return [i["person"]["handle"] for i in items if i["person"]]


def notices(s, uid=A):
    r = get(s, "/api/notifications", uid)
    assert r.status_code == 200, r.text
    return r.json()


def discover(s, uid=A, qs=""):
    r = get(s, f"/api/discover{qs}", uid)
    assert r.status_code == 200, r.text
    return r.json()


def code(r):
    return r.json()["code"]


@pytest.fixture
def trio(stack):
    """Alice (A), Bea (B) and Cy (C), all published. D exists but never publishes."""
    add_user(stack.admin, C, None)
    add_user(stack.admin, D, None)
    person(stack, A, "alice", "Alice")
    person(stack, B, "bea", "Bea")
    person(stack, C, "cy_c", "Cy")
    return stack


# ---- access ----------------------------------------------------------------------------------
def test_every_endpoint_needs_authentication(stack):
    u = uuid.uuid4()
    for method, path in (
        ("get", "/api/discover"), ("get", "/api/people/following"), ("post", "/api/follows/x"),
        ("delete", "/api/follows/x"), ("post", "/api/connections"),
        ("post", f"/api/connections/{u}/accept"), ("post", f"/api/connections/{u}/decline"),
        ("delete", f"/api/connections/{u}"), ("post", "/api/blocks"), ("delete", f"/api/blocks/{u}"),
        ("get", "/api/notifications"), ("post", "/api/notifications/read"), ("get", "/api/circles"),
        ("get", "/api/circles/discover"), ("post", "/api/circles"), ("get", f"/api/circles/{u}"),
        ("patch", f"/api/circles/{u}"), ("delete", f"/api/circles/{u}"),
        ("post", f"/api/circles/{u}/join"), ("post", f"/api/circles/{u}/leave"),
        ("post", f"/api/circles/requests/{u}/approve"), ("post", f"/api/circles/requests/{u}/deny"),
        ("delete", f"/api/circles/members/{u}"), ("post", f"/api/circles/members/{u}/role"),
    ):  # fmt: skip
        assert getattr(stack.client, method)(path).status_code == 401, path


def test_the_api_roles_have_no_access_to_social_tables_or_helpers(trio):
    s = trio
    for table in ("follows", "connections", "blocks", "notifications", "circles", "circle_members",
                  "circle_requests", "circle_bans", "social_events", "social_limits"):  # fmt: skip
        for role in ("anon", "authenticated"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                with s.admin.transaction():
                    s.admin.execute(f"set local role {role}")
                    s.admin.execute(f"select * from public.{table}")
    for fn, args in (("social_notify", "%s, 'new_follower', %s, null"), ("social_hit", "%s, 'follow'"),
                     ("social_person", "%s"), ("social_target", "%s, 'bea'")):  # fmt: skip
        n = args.count("%s")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with s.admin.transaction():
                s.admin.execute("set local role authenticated")
                s.admin.execute(f"select public.{fn}({args})", [A, B][:n])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with s.admin.transaction():
            s.admin.execute("set local role anon")
            s.admin.execute("select public.social_discover(10, 0)")


# ---- follows ---------------------------------------------------------------------------------
def test_follow_is_idempotent_notifies_once_and_unfollow_removes(trio):
    s = trio
    for _ in range(2):
        r = post(s, "/api/follows/bea", {}, A)
        assert r.status_code == 200 and r.json() == {"following": True}
    assert count(s, "follows") == 1
    assert handles(people(s, "following")) == ["bea"]
    assert handles(people(s, "followers", B)) == ["alice"]
    n = notices(s, B)
    assert n["unread"] == 1 and n["items"][0]["kind"] == "new_follower"
    assert n["items"][0]["actor"] == {
        "handle": "alice",
        "display_name": "Alice",
        "has_avatar": False,
    }
    assert delete(s, "/api/follows/bea").json() == {"following": False}
    assert delete(s, "/api/follows/bea").status_code == 200  # repeat is fine
    assert people(s, "following") == []
    post(s, "/api/follows/bea", {}, A)  # follow again: the unread notice is not duplicated
    assert notices(s, B)["unread"] == 1


def test_following_needs_your_own_published_page(trio):
    r = post(trio, "/api/follows/bea", {}, D)
    assert r.status_code == 422 and code(r) == "profile_required"
    person(trio, D, "dee", published=False)
    assert code(post(trio, "/api/follows/bea", {}, D)) == "profile_required"


def test_unknown_unpublished_and_self_targets(trio):
    s = trio
    person(s, D, "ghosty", published=False)
    assert code(post(s, "/api/follows/ghosty", {}, A)) == "not_found"
    assert code(post(s, "/api/follows/nobody_here", {}, A)) == "not_found"
    r = post(s, "/api/follows/alice", {}, A)
    assert r.status_code == 422 and code(r) == "invalid_target"
    assert post(s, "/api/follows/%27%3B--", {}, A).status_code == 404
    assert count(s, "follows") == 0


def test_a_person_who_unpublishes_disappears_from_every_list(trio):
    s = trio
    post(s, "/api/follows/bea", {}, A)
    post(s, "/api/connections", {"handle": "bea"}, A)
    assert handles(people(s, "following")) == ["bea"]
    s.admin.execute("update public.public_profiles set published_at = null where handle = 'bea'")
    assert people(s, "following") == [] and people(s, "requests_out") == []
    s.admin.execute("update public.public_profiles set published_at = now() where handle = 'bea'")
    assert handles(people(s, "following")) == ["bea"]  # kept, not erased


# ---- connections ------------------------------------------------------------------------------
def conn_id(s, uid=A, kind="requests_out"):
    return people(s, kind, uid)[0]["id"]


def test_request_accept_remove(trio):
    s = trio
    r = post(s, "/api/connections", {"handle": "bea"}, A)
    assert r.status_code == 200 and r.json()["state"] == "pending_out"
    cid = r.json()["id"]
    assert post(s, "/api/connections", {"handle": "bea"}, A).json() == r.json()  # idempotent
    assert count(s, "connections") == 1
    assert handles(people(s, "requests_out")) == ["bea"] and handles(
        people(s, "requests_in", B)
    ) == ["alice"]
    assert notices(s, B)["items"][0]["kind"] == "connection_request"
    ok = post(s, f"/api/connections/{cid}/accept", {}, B)
    assert ok.status_code == 200 and ok.json()["state"] == "connected"
    assert handles(people(s, "connections")) == ["bea"] and handles(
        people(s, "connections", B)
    ) == ["alice"]
    assert people(s, "requests_out") == [] and people(s, "requests_in", B) == []
    assert notices(s, A)["items"][0]["kind"] == "connection_accepted"
    assert post(s, "/api/connections", {"handle": "bea"}, A).json()["state"] == "connected"
    assert delete(s, f"/api/connections/{cid}", B).json() == {"state": "none", "id": None}
    assert people(s, "connections") == [] and count(s, "connections") == 0
    assert post(s, "/api/connections", {"handle": "alice"}, B).json()["state"] == "pending_out"


def test_only_the_addressee_can_answer_and_strangers_see_nothing(trio):
    s = trio
    cid = post(s, "/api/connections", {"handle": "bea"}, A).json()["id"]
    for who in (A, C, D):  # requester, a third person, a user with no page
        r = post(s, f"/api/connections/{cid}/accept", {}, who)
        assert r.status_code == 404 and code(r) == "not_found"
        assert post(s, f"/api/connections/{cid}/decline", {}, who).status_code == 404
    assert delete(s, f"/api/connections/{cid}", C).status_code == 404
    assert count(s, "connections", "status = 'pending'") == 1
    assert people(s, "requests_in", C) == [] and people(s, "connections", C) == []


def test_crossing_requests_accept_each_other(trio):
    s = trio
    post(s, "/api/connections", {"handle": "bea"}, A)
    r = post(s, "/api/connections", {"handle": "alice"}, B)
    assert r.json()["state"] == "connected"
    assert count(s, "connections") == 1 and count(s, "connections", "status = 'accepted'") == 1
    assert notices(s, A)["items"][0]["kind"] == "connection_accepted"


def test_decline_has_a_cooldown_and_tells_nobody(trio):
    s = trio
    cid = post(s, "/api/connections", {"handle": "bea"}, A).json()["id"]
    assert post(s, f"/api/connections/{cid}/decline", {}, B).json()["state"] == "declined"
    assert people(s, "requests_in", B) == [] and people(s, "requests_out") == []
    assert notices(s, B)["items"] == []  # the request notice is withdrawn
    assert all(i["kind"] != "connection_declined" for i in notices(s, A)["items"])
    for who, handle in ((A, "bea"), (B, "alice")):
        r = post(s, "/api/connections", {"handle": handle}, who)
        assert r.status_code == 409 and code(r) == "cooldown" and int(r.headers["retry-after"]) > 0
    assert post(s, f"/api/connections/{cid}/accept", {}, B).status_code == 409  # no longer pending
    s.admin.execute("update public.connections set responded_at = now() - interval '8 days'")
    r = post(s, "/api/connections", {"handle": "bea"}, A)
    assert r.status_code == 200 and r.json()["state"] == "pending_out"
    assert count(s, "connections") == 1


def test_requester_cancels_but_addressee_uses_decline(trio):
    s = trio
    cid = post(s, "/api/connections", {"handle": "bea"}, A).json()["id"]
    assert code(delete(s, f"/api/connections/{cid}", B)) == "not_pending"
    assert delete(s, f"/api/connections/{cid}", A).json()["state"] == "none"
    assert count(s, "connections") == 0 and notices(s, B)["items"] == []
    assert delete(s, f"/api/connections/{cid}", A).status_code == 404


def test_pair_integrity_is_enforced_by_the_database(trio):
    s = trio
    ids = sorted([str(A), str(B)])
    s.admin.execute("insert into public.connections (user_a, user_b, requester_id, status)"
                    " values (%s, %s, %s, 'pending')", [ids[0], ids[1], A])  # fmt: skip
    for sql in (
        f"insert into public.connections (user_a, user_b, requester_id, status) values ('{ids[0]}', '{ids[1]}', '{A}', 'accepted')",
        f"insert into public.connections (user_a, user_b, requester_id, status) values ('{ids[1]}', '{ids[0]}', '{A}', 'pending')",
        f"insert into public.connections (user_a, user_b, requester_id, status) values ('{ids[0]}', '{C}', '{D}', 'pending')",
        f"insert into public.follows (follower_id, followee_id) values ('{A}', '{A}')",
    ):  # fmt: skip
        with pytest.raises(psycopg.errors.IntegrityError):
            s.admin.execute(sql)
    with pytest.raises(psycopg.errors.CheckViolation):
        s.admin.execute("update public.connections set status = 'accepted'")  # needs responded_at


# ---- blocks -----------------------------------------------------------------------------------
def test_blocking_removes_every_link_and_hides_both_ways(trio):
    s = trio
    post(s, "/api/follows/bea", {}, A)
    post(s, "/api/follows/alice", {}, B)
    cid = post(s, "/api/connections", {"handle": "bea"}, A).json()["id"]
    post(s, f"/api/connections/{cid}/accept", {}, B)
    assert notices(s, A)["items"] and notices(s, B)["items"]
    r = post(s, "/api/blocks", {"handle": "bea"}, A)
    assert r.status_code == 200 and r.json()["blocked"] is True
    assert count(s, "follows") == 0 and count(s, "connections") == 0
    assert notices(s, A)["items"] == [] and notices(s, B)["items"] == []
    assert [i["handle"] for i in discover(s, A)] == ["cy_c"]
    assert [i["handle"] for i in discover(s, B)] == ["cy_c"]
    assert handles(people(s, "blocked")) == ["bea"]
    assert people(s, "blocked", B) == []  # the blocked person is not told


def test_a_blocked_person_gets_the_same_answer_as_for_a_stranger(trio):
    s = trio
    post(s, "/api/blocks", {"handle": "bea"}, A)
    for path, body in (("/api/follows/alice", {}), ("/api/connections", {"handle": "alice"})):
        blocked = post(s, path, body, B)
        unknown = post(
            s, path.replace("alice", "nobody_here"), {"handle": "nobody_here"} if body else {}, B
        )
        assert (blocked.status_code, blocked.json()) == (unknown.status_code, unknown.json())
    assert (
        count(s, "follows") == 0 and count(s, "connections") == 0 and count(s, "notifications") == 0
    )


def test_blocking_works_in_both_directions_and_unblocking_restores_nothing(trio):
    s = trio
    post(s, "/api/follows/bea", {}, A)
    bid = post(s, "/api/blocks", {"handle": "bea"}, A).json()["id"]
    assert post(s, "/api/blocks", {"handle": "bea"}, A).json()["id"] == bid  # idempotent
    assert count(s, "blocks") == 1
    assert delete(s, f"/api/blocks/{bid}", B).status_code == 404  # only the blocker
    assert delete(s, f"/api/blocks/{bid}", A).json()["blocked"] is False
    assert delete(s, f"/api/blocks/{bid}", A).status_code == 404
    assert people(s, "following") == []  # the follow did not come back
    assert post(s, "/api/follows/bea", {}, A).status_code == 200


def test_the_database_refuses_a_link_between_blocked_users(trio):
    s = trio
    post(s, "/api/blocks", {"handle": "bea"}, A)
    with pytest.raises(psycopg.errors.CheckViolation):
        s.admin.execute(
            "insert into public.follows (follower_id, followee_id) values (%s, %s)", [B, A]
        )
    with pytest.raises(psycopg.errors.CheckViolation):
        s.admin.execute(
            "insert into public.connections (user_a, user_b, requester_id, status)"
            " select least(%s::uuid, %s::uuid), greatest(%s::uuid, %s::uuid), %s, 'pending'",
            [A, B, A, B, A],
        )


def test_you_can_block_someone_and_a_block_survives_their_unpublishing(trio):
    s = trio
    bid = post(s, "/api/blocks", {"handle": "bea"}, A).json()["id"]
    s.admin.execute("update public.public_profiles set published_at = null where handle = 'bea'")
    listed = people(s, "blocked")
    assert listed[0]["person"] is None and listed[0]["id"] == bid  # neutral entry, still removable
    assert delete(s, f"/api/blocks/{bid}").status_code == 200


def test_self_and_unknown_blocks(trio):
    assert code(post(trio, "/api/blocks", {"handle": "alice"}, A)) == "invalid_target"
    assert code(post(trio, "/api/blocks", {"handle": "nobody_here"}, A)) == "not_found"
    assert post(trio, "/api/blocks", {"handle": "bea", "user_id": str(B)}, A).status_code == 422


# ---- notifications ----------------------------------------------------------------------------
def test_notifications_read_state_and_isolation(trio):
    s = trio
    post(s, "/api/follows/bea", {}, A)
    post(s, "/api/follows/bea", {}, C)
    n = notices(s, B)
    assert n["unread"] == 2 and {i["actor"]["handle"] for i in n["items"]} == {"alice", "cy_c"}
    one = n["items"][0]["id"]
    assert notices(s, A)["items"] == []
    assert post(s, "/api/notifications/read", {"ids": [one]}, A).json() == {
        "updated": 0
    }  # not theirs
    assert post(s, "/api/notifications/read", {"ids": [one]}, B).json() == {"updated": 1}
    assert notices(s, B)["unread"] == 1
    assert post(s, "/api/notifications/read", {}, B).json() == {"updated": 1}
    assert notices(s, B)["unread"] == 0 and all(i["read"] for i in notices(s, B)["items"])
    assert post(s, "/api/notifications/read", {"ids": "x"}, B).status_code == 422


# ---- discovery --------------------------------------------------------------------------------
def test_discovery_lists_other_published_people_only(trio):
    s = trio
    person(s, D, "dee", published=False)
    got = discover(s)
    assert {i["handle"] for i in got} == {"bea", "cy_c"}
    assert all(i["reasons"] == ["Recently published"] and i["shared_count"] == 0 for i in got)
    assert discover(s, D) != [] and "dee" not in {i["handle"] for i in discover(s, D)}
    assert "alice" not in {i["handle"] for i in got}


def test_discovery_matches_only_explicitly_public_attributes(trio):
    s = trio
    author(s, "Folklore", "Likes folk tales.", A, "interest")
    author(s, "Secret hobby", "Private to Alice.", A, "interest")
    author(s, "  FOLKLORE ", "Collects tales.", B, "interest")
    author(s, "Secret hobby", "Private to Bea.", B, "interest")
    make_public(s, "Folklore", A)
    make_public(s, "FOLKLORE", B)
    got = {i["handle"]: i for i in discover(s)}
    assert got["bea"]["shared_attributes"] == [{"category": "interest", "label": "FOLKLORE"}]
    assert (
        got["bea"]["reasons"] == ["You both: FOLKLORE (interest)"]
        and got["bea"]["shared_count"] == 1
    )
    assert got["cy_c"]["shared_count"] == 0
    assert "Secret hobby" not in json.dumps(got)  # private on both sides: never matched or shown
    assert [i["handle"] for i in discover(s)][0] == "bea"  # shared first


def test_a_private_attribute_of_the_viewer_or_candidate_never_matches(trio):
    s = trio
    author(s, "Chess", "Plays chess.", A, "interest")  # Alice keeps it private
    author(s, "Chess", "Plays chess.", B, "interest")
    make_public(s, "Chess", B)
    got = {i["handle"]: i for i in discover(s)}
    assert got["bea"]["shared_count"] == 0 and got["bea"]["shared_attributes"] == []
    make_public(s, "Chess", A)
    assert {i["handle"]: i for i in discover(s)}["bea"]["shared_count"] == 1
    # And a candidate's private attribute is not matched when the viewer's is public.
    s.admin.execute(
        "update public.identity_attributes set visibility = 'private', version = version + 1 where user_id = %s",
        [B],
    )
    assert {i["handle"]: i for i in discover(s)}["bea"]["shared_count"] == 0


def test_connections_only_visibility_is_not_used_by_discovery(trio):
    s = trio
    author(s, "Tarot", "Reads tarot.", A, "interest")
    author(s, "Tarot", "Reads tarot.", B, "interest")
    make_public(s, "Tarot", A)
    s.admin.execute(
        "update public.identity_attributes set visibility = 'connections', version = version + 1 where user_id = %s",
        [B],
    )
    assert {i["handle"]: i for i in discover(s)}["bea"]["shared_count"] == 0


def test_an_unpublished_candidates_public_attributes_are_not_used(trio):
    s = trio
    author(s, "Maps", "Collects maps.", A, "interest")
    author(s, "Maps", "Collects maps.", D, "interest")
    make_public(s, "Maps", A)
    make_public(s, "Maps", D)
    person(s, D, "dee", published=False)
    assert "dee" not in {i["handle"] for i in discover(s)}


def test_interests_match_only_when_both_chose_to_show_them(stack):
    s = stack
    person(s, A, "alice", "Alice", ["music", "books"], show_interests=False)
    person(s, B, "bea", "Bea", ["music", "film"], show_interests=True)
    got = discover(s)[0]
    assert got["shared_interests"] == [] and got["reasons"] == ["Recently published"]
    s.admin.execute(
        "update public.public_profiles set show_interests = true where handle = 'alice'"
    )
    got = discover(s)[0]
    assert got["shared_interests"] == [{"id": "music", "label": "Music"}]
    assert got["reasons"] == ["You both chose the interest Music"]
    s.admin.execute("update public.public_profiles set show_interests = false where handle = 'bea'")
    assert discover(s)[0]["shared_interests"] == []  # B no longer shows interests


def test_discovery_output_is_an_allowlist(trio):
    s = trio
    s.admin.execute(
        "update public.profiles set introduction = 'I write at night.' where user_id = %s", [B]
    )
    s.admin.execute(
        "update public.public_profiles set show_introduction = true where handle = 'bea'"
    )
    item = {i["handle"]: i for i in discover(s)}["bea"]
    assert set(item) == {"handle", "display_name", "has_avatar", "introduction", "cards",
                         "shared_attributes", "shared_interests", "reasons", "shared_count",
                         "following", "connection"}  # fmt: skip
    assert item["introduction"] == "I write at night."
    text = json.dumps(discover(s))
    for bad in PRIVATE + (str(A), str(B), str(C)):
        assert bad not in text, bad
    assert item["connection"] == {"state": "none", "id": None}


def test_discovery_shows_relation_state(trio):
    s = trio
    post(s, "/api/follows/bea", {}, A)
    post(s, "/api/connections", {"handle": "cy_c"}, C)
    cid = post(s, "/api/connections", {"handle": "alice"}, B).json()["id"]
    got = {i["handle"]: i for i in discover(s)}
    assert got["bea"]["following"] is True and got["bea"]["connection"] == {
        "state": "pending_in",
        "id": cid,
    }
    assert got["cy_c"]["connection"]["state"] == "none"
    assert {i["handle"]: i for i in discover(s, C)}["alice"]["connection"]["state"] == "none"
    assert {i["handle"]: i for i in discover(s, B)}["alice"]["connection"]["state"] == "pending_out"


def test_discovery_paging_and_validation(trio):
    s = trio
    assert [i["handle"] for i in discover(s, A, "?limit=1")] != []
    first = discover(s, A, "?limit=1&offset=0")[0]["handle"]
    second = discover(s, A, "?limit=1&offset=1")[0]["handle"]
    assert first != second and discover(s, A, "?limit=1&offset=2") == []
    for qs in ("?limit=0", "?limit=31", "?offset=-1", "?limit=x"):
        assert get(s, f"/api/discover{qs}").status_code == 422


def test_discovery_shows_chosen_cards_only_and_never_unchosen_ones(made):
    s, _ = made
    add_user(s.admin, C, None)
    make_public(s)
    cards = get(s, "/api/cards").json()["cards"]
    go_public(s, choices(card_ids=[cards[0]["id"]], show_display_name=True), "alice")
    s.admin.execute("update public.profiles set display_name = 'Alice' where user_id = %s", [A])
    person(s, B, "bea", "Bea")
    got = {i["handle"]: i for i in discover(s, B)}["alice"]
    assert [c["id"] for c in got["cards"]] == [cards[0]["id"]]
    assert set(got["cards"][0]) == {"id", "lens", "title", "description", "claims", "art"}
    text = json.dumps(got)
    for bad in PRIVATE + ("title_source", "content_hash", str(A)):
        assert bad not in text, bad
    # A card with a claim that stops being public leaves discovery at once.
    a = next(x for x in cards[0]["content"]["claims"])
    s.admin.execute(
        "update public.identity_attributes set visibility = 'private', version = version + 1 where id = %s",
        [a["attribute_id"]],
    )
    assert {i["handle"]: i for i in discover(s, B)}["alice"]["cards"] == []


# ---- circles ----------------------------------------------------------------------------------
def new_circle(
    s, uid=A, name="Night readers", visibility="public", description="We read at night."
):
    r = post(
        s, "/api/circles", {"name": name, "description": description, "visibility": visibility}, uid
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def circle(s, cid, uid=A):
    r = get(s, f"/api/circles/{cid}", uid)
    assert r.status_code == 200, r.text
    return r.json()


def test_create_edit_and_delete_a_circle(trio):
    s = trio
    cid = new_circle(s)
    c = circle(s, cid)
    assert (c["name"], c["visibility"], c["my_role"], c["member_count"]) == (
        "Night readers",
        "public",
        "owner",
        1,
    )
    assert [m["role"] for m in c["members"]] == ["owner"] and c["members"][0]["person"][
        "handle"
    ] == "alice"
    r = patch(
        s,
        f"/api/circles/{cid}",
        {"name": "Dawn readers", "description": "", "visibility": "private"},
    )
    assert r.status_code == 200
    c = circle(s, cid)
    assert (c["name"], c["description"], c["visibility"]) == ("Dawn readers", None, "private")
    assert (
        patch(s, f"/api/circles/{cid}", {"name": "Hijack", "visibility": "public"}, B).status_code
        == 404
    )
    assert delete(s, f"/api/circles/{cid}", B).status_code == 404
    assert delete(s, f"/api/circles/{cid}").json() == {"deleted": True}
    assert get(s, f"/api/circles/{cid}").status_code == 404 and count(s, "circle_members") == 0


def test_circle_validation_and_limits(trio):
    s = trio
    for body in ({"name": "ab", "visibility": "public"}, {"name": "x" * 49, "visibility": "public"},
                 {"name": "Good name", "visibility": "secret"}, {"name": "Good name", "description": "a\nb", "visibility": "public"},
                 ):  # fmt: skip
        r = post(s, "/api/circles", body)
        assert r.status_code in (422,), body
    r = post(s, "/api/circles", {"name": "Prayer group", "visibility": "public"})
    assert r.status_code == 422 and code(r) == "sensitive_category"
    assert (
        code(
            post(
                s,
                "/api/circles",
                {"name": "Fine name", "description": "Democrat meetups", "visibility": "public"},
            )
        )
        == "sensitive_category"
    )
    assert (
        post(
            s, "/api/circles", {"name": "Fine name", "visibility": "public", "owner_id": str(B)}
        ).status_code
        == 422
    )
    s.admin.execute("update public.social_limits set per_hour = 50, per_day = 50")
    for i in range(5):
        new_circle(s, name=f"Circle number {i}")
    r = post(s, "/api/circles", {"name": "One too many", "visibility": "public"})
    assert r.status_code == 409 and code(r) == "circle_limit"
    assert (
        code(post(s, "/api/circles", {"name": "No page", "visibility": "public"}, D))
        == "profile_required"
    )


def test_public_circle_joins_at_once_and_is_listed(trio):
    s = trio
    cid = new_circle(s)
    listed = get(s, "/api/circles/discover", B).json()
    assert [(c["name"], c["member_count"], c["my_role"]) for c in listed] == [
        ("Night readers", 1, None)
    ]
    assert post(s, f"/api/circles/{cid}/join", {}, B).json() == {"state": "member"}
    assert post(s, f"/api/circles/{cid}/join", {}, B).json() == {"state": "member"}  # idempotent
    c = circle(s, cid, B)
    assert c["my_role"] == "member" and c["member_count"] == 2
    assert [m["person"]["handle"] for m in c["members"]] == ["alice", "bea"]
    assert all(m["member_id"] is None for m in c["members"])  # ids only for moderators
    assert get(s, "/api/circles/discover", B).json()[0]["my_role"] == "member"
    mine = get(s, "/api/circles", B).json()
    assert [(m["name"], m["my_role"]) for m in mine["member"]] == [("Night readers", "member")]
    assert post(s, f"/api/circles/{cid}/leave", {}, B).json() == {"state": "none"}
    assert circle(s, cid, A)["member_count"] == 1
    assert code(post(s, f"/api/circles/{cid}/leave", {}, A)) == "owner_cannot_leave"
    assert code(post(s, f"/api/circles/{cid}/join", {}, D)) == "profile_required"


def test_private_circle_is_hidden_and_needs_approval(trio):
    s = trio
    cid = new_circle(s, visibility="private")
    assert get(s, "/api/circles/discover", B).json() == []
    glimpse = circle(s, cid, B)  # the link holder sees only name and description
    assert (
        glimpse["members"] is None
        and glimpse["member_count"] is None
        and glimpse["my_state"] == "none"
    )
    assert glimpse["requests"] is None
    assert post(s, f"/api/circles/{cid}/join", {}, B).json() == {"state": "requested"}
    assert post(s, f"/api/circles/{cid}/join", {}, B).json() == {"state": "requested"}
    assert circle(s, cid, B)["my_state"] == "requested"
    assert get(s, "/api/circles", B).json()["requested"] == [{"id": cid, "name": "Night readers"}]
    n = notices(s, A)["items"][0]
    assert n["kind"] == "circle_join_request" and n["circle"]["name"] == "Night readers"
    reqs = circle(s, cid, A)["requests"]
    assert [r["person"]["handle"] for r in reqs] == ["bea"]
    assert circle(s, cid, B)["requests"] is None
    assert (
        post(s, f"/api/circles/requests/{reqs[0]['id']}/approve", {}, B).status_code == 404
    )  # not a moderator
    assert post(s, f"/api/circles/requests/{reqs[0]['id']}/approve", {}, C).status_code == 404
    assert post(s, f"/api/circles/requests/{reqs[0]['id']}/approve", {}, A).json() == {
        "state": "approved"
    }
    assert circle(s, cid, B)["my_role"] == "member" and circle(s, cid, B)["members"]
    assert notices(s, B)["items"][0]["kind"] == "circle_request_approved"
    assert code(post(s, f"/api/circles/requests/{reqs[0]['id']}/approve", {}, A)) == "not_found"


def test_denied_requests_cool_down_and_tell_nobody(trio):
    s = trio
    cid = new_circle(s, visibility="private")
    post(s, f"/api/circles/{cid}/join", {}, B)
    rid = circle(s, cid)["requests"][0]["id"]
    assert post(s, f"/api/circles/requests/{rid}/deny", {}, A).json() == {"state": "denied"}
    assert notices(s, B)["items"] == [] and notices(s, A)["items"] == []
    assert code(post(s, f"/api/circles/requests/{rid}/deny", {}, A)) == "not_pending"
    r = post(s, f"/api/circles/{cid}/join", {}, B)
    assert r.status_code == 409 and code(r) == "cooldown" and "retry-after" in r.headers
    s.admin.execute("update public.circle_requests set decided_at = now() - interval '8 days'")
    assert post(s, f"/api/circles/{cid}/join", {}, B).json() == {"state": "requested"}


def test_roles_moderators_and_removal(trio):
    s = trio
    cid = new_circle(s)
    for u in (B, C):
        post(s, f"/api/circles/{cid}/join", {}, u)
    members = {m["person"]["handle"]: m for m in circle(s, cid)["members"]}
    bea, cy = members["bea"]["member_id"], members["cy_c"]["member_id"]
    assert (
        post(s, f"/api/circles/members/{bea}/role", {"role": "moderator"}, B).status_code == 404
    )  # owner only
    assert post(s, f"/api/circles/members/{bea}/role", {"role": "owner"}, A).status_code == 422
    assert post(s, f"/api/circles/members/{bea}/role", {"role": "moderator"}, A).json() == {
        "role": "moderator"
    }
    assert [m["role"] for m in circle(s, cid, B)["members"]] == ["owner", "moderator", "member"]
    assert all(m["member_id"] for m in circle(s, cid, B)["members"])  # moderators get ids
    owner = members["alice"]["member_id"]
    assert code(delete(s, f"/api/circles/members/{owner}", B)) == "forbidden"
    assert code(delete(s, f"/api/circles/members/{bea}", B)) == "use_leave"
    assert code(delete(s, f"/api/circles/members/{owner}", A)) == "use_leave"
    assert delete(s, f"/api/circles/members/{cy}", C).status_code == 404  # a member cannot remove
    assert delete(s, f"/api/circles/members/{cy}", D).status_code == 404
    assert delete(s, f"/api/circles/members/{cy}", B).json() == {"removed": True}  # a moderator can
    assert circle(s, cid)["member_count"] == 2
    assert post(s, f"/api/circles/{cid}/join", {}, C).json() == {
        "state": "member"
    }  # not banned: may return
    cy = {m["person"]["handle"]: m for m in circle(s, cid)["members"]}["cy_c"]["member_id"]
    assert delete(s, f"/api/circles/members/{cy}?ban=true", A).status_code == 200
    r = post(s, f"/api/circles/{cid}/join", {}, C)
    assert r.status_code == 404 and get(s, f"/api/circles/{cid}", C).status_code == 404
    assert [
        c["id"] for c in get(s, "/api/circles/discover", C).json()
    ] == []  # banned: not even listed


def test_moderators_cannot_remove_each_other_and_are_capped(trio):
    s = trio
    cid = new_circle(s)
    for u in (B, C):
        post(s, f"/api/circles/{cid}/join", {}, u)
    m = {x["person"]["handle"]: x["member_id"] for x in circle(s, cid)["members"]}
    for n in ("bea", "cy_c"):
        assert (
            post(s, f"/api/circles/members/{m[n]}/role", {"role": "moderator"}, A).status_code
            == 200
        )
    assert code(delete(s, f"/api/circles/members/{m['cy_c']}", B)) == "forbidden"
    # Fill the Circle with extra members directly, then promote until the cap of five.
    s.admin.execute(
        "insert into auth.users (id, email) select gen_random_uuid(), 'm' || g || '@example.com' from generate_series(1, 4) g"
    )
    s.admin.execute(
        "insert into public.circle_members (circle_id, user_id, role) select %s, id, 'member'"
        " from auth.users where email like 'm%%@example.com'",
        [cid],
    )
    extra = [
        r[0]
        for r in s.admin.execute(
            "select id from public.circle_members where role = 'member' order by id"
        ).fetchall()
    ]
    s.admin.execute("update public.social_limits set per_hour = 100, per_day = 100")
    promoted = [post(s, f"/api/circles/members/{x}/role", {"role": "moderator"}, A) for x in extra]
    assert [r.status_code for r in promoted] == [200, 200, 200, 409] and code(
        promoted[-1]
    ) == "moderator_limit"
    assert (
        post(s, f"/api/circles/members/{extra[0]}/role", {"role": "member"}, A).status_code == 200
    )  # demote


def test_circle_cannot_have_two_owners_or_duplicate_members(trio):
    s = trio
    cid = new_circle(s)
    post(s, f"/api/circles/{cid}/join", {}, B)
    with pytest.raises(psycopg.errors.UniqueViolation):
        s.admin.execute("update public.circle_members set role = 'owner' where user_id = %s", [B])
    with pytest.raises(psycopg.errors.UniqueViolation):
        s.admin.execute(
            "insert into public.circle_members (circle_id, user_id, role) values (%s, %s, 'member')",
            [cid, B],
        )


def test_circle_size_cap(trio):
    s = trio
    cid = new_circle(s)
    s.admin.execute("alter table public.circle_members disable trigger user")
    s.admin.execute(
        "insert into auth.users (id, email) select gen_random_uuid(), 'u' || g || '@example.com' from generate_series(1, 199) g"
    )
    s.admin.execute(
        "insert into public.circle_members (circle_id, user_id, role) select %s, id, 'member' from auth.users"
        " where email like 'u%%@example.com' and id not in (select user_id from public.circle_members where circle_id = %s)",
        [cid, cid],
    )
    assert s.admin.execute("select count(*) from public.circle_members").fetchone()[0] == 200
    r = post(s, f"/api/circles/{cid}/join", {}, B)
    assert r.status_code == 409 and code(r) == "circle_full"


def test_circle_member_lists_hide_people_who_unpublished(trio):
    s = trio
    cid = new_circle(s)
    post(s, f"/api/circles/{cid}/join", {}, B)
    s.admin.execute("update public.public_profiles set published_at = null where handle = 'bea'")
    members = circle(s, cid, C)["members"]
    assert [m["person"]["handle"] if m["person"] else None for m in members] == ["alice", None]
    assert circle(s, cid, A)["member_count"] == 2
    assert "bea" not in json.dumps(circle(s, cid, C))


def test_blocks_apply_between_a_person_and_a_circle_owner(trio):
    s = trio
    pub, priv = (
        new_circle(s, name="Open circle"),
        new_circle(s, name="Closed circle", visibility="private"),
    )
    post(s, f"/api/circles/{priv}/join", {}, B)
    post(s, "/api/blocks", {"handle": "bea"}, A)
    assert count(s, "circle_requests") == 0  # their request left with the block
    for cid in (pub, priv):
        assert post(s, f"/api/circles/{cid}/join", {}, B).status_code == 404
        assert get(s, f"/api/circles/{cid}", B).status_code == 404
    assert get(s, "/api/circles/discover", B).json() == []
    assert [c["name"] for c in get(s, "/api/circles/discover", C).json()] == ["Open circle"]


def test_leaving_clears_a_pending_request_and_unpublished_owner_hides_the_circle(trio):
    s = trio
    cid = new_circle(s, visibility="private")
    post(s, f"/api/circles/{cid}/join", {}, B)
    post(s, f"/api/circles/{cid}/leave", {}, B)
    assert count(s, "circle_requests") == 0 and circle(s, cid, B)["my_state"] == "none"
    pub = new_circle(s, name="Public one")
    s.admin.execute("update public.public_profiles set published_at = null where handle = 'alice'")
    assert get(s, "/api/circles/discover", B).json() == []
    assert (
        pub and get(s, f"/api/circles/{pub}", B).status_code == 200
    )  # a link still opens it, listing does not


def test_nobody_can_read_or_change_what_they_are_not_part_of(trio):
    s = trio
    cid = new_circle(s, visibility="private")
    other = uuid.uuid4()
    for method, path in (("get", f"/api/circles/{other}"), ("post", f"/api/circles/{other}/join")):
        assert getattr(s.client, method)(path, headers=h(B)).status_code == 404
    assert circle(s, cid, C)["members"] is None
    assert (
        post(s, f"/api/circles/members/{uuid.uuid4()}/role", {"role": "moderator"}, A).status_code
        == 404
    )
    assert delete(s, f"/api/circles/members/{uuid.uuid4()}", A).status_code == 404


# ---- rate limits ------------------------------------------------------------------------------
def test_rate_limits_trigger_and_recover(trio):
    s = trio
    s.admin.execute("update public.social_limits set per_hour = 2 where kind = 'follow'")
    names = ["bea", "cy_c"]
    assert post(s, "/api/follows/bea", {}, A).status_code == 200
    assert post(s, "/api/follows/cy_c", {}, A).status_code == 200
    r = post(s, "/api/follows/bea", {}, A)
    assert r.status_code == 429 and code(r) == "rate_limited" and int(r.headers["retry-after"]) > 0
    assert names and count(s, "social_events", "kind = 'follow'") == 2
    assert post(s, "/api/follows/cy_c", {}, B).status_code == 200  # limits are per user
    s.admin.execute("update public.social_events set created_at = now() - interval '2 hours'")
    assert post(s, "/api/follows/bea", {}, A).status_code == 200  # the hour passed


def test_daily_ceiling_and_independent_kinds(trio):
    s = trio
    s.admin.execute(
        "update public.social_limits set per_hour = 50, per_day = 1 where kind = 'follow'"
    )
    assert post(s, "/api/follows/bea", {}, A).status_code == 200
    assert code(post(s, "/api/follows/cy_c", {}, A)) == "rate_limited"
    assert post(s, "/api/connections", {"handle": "bea"}, A).status_code == 200  # another kind


def test_connection_requests_discovery_and_creation_are_limited(trio):
    s = trio
    s.admin.execute(
        "update public.social_limits set per_hour = 1 where kind in ('connect', 'discover', 'circle_create')"
    )
    assert post(s, "/api/connections", {"handle": "bea"}, A).status_code == 200
    assert code(post(s, "/api/connections", {"handle": "cy_c"}, A)) == "rate_limited"
    assert get(s, "/api/discover").status_code == 200
    assert get(s, "/api/discover").status_code == 429
    assert get(s, "/api/circles/discover").status_code == 429  # shares the discovery budget
    new_circle(s)
    assert (
        post(s, "/api/circles", {"name": "Second one", "visibility": "public"}).status_code == 429
    )


def test_failed_attempts_do_not_burn_the_limit_and_events_are_pruned(trio):
    s = trio
    s.admin.execute("update public.social_limits set per_hour = 2 where kind = 'follow'")
    for _ in range(4):
        assert post(s, "/api/follows/nobody_here", {}, A).status_code == 404
    assert post(s, "/api/follows/bea", {}, A).status_code == 200
    s.admin.execute("update public.social_events set created_at = now() - interval '3 days'")
    post(s, "/api/follows/cy_c", {}, A)
    assert count(s, "social_events", "created_at < now() - interval '2 days'") == 0


# ---- erase and deletion -----------------------------------------------------------------------
def test_erasing_removes_social_data_but_keeps_blocks(trio):
    s = trio
    post(s, "/api/follows/bea", {}, A)
    post(s, "/api/follows/alice", {}, B)
    post(s, "/api/connections", {"handle": "cy_c"}, A)
    cid = new_circle(s)
    other = new_circle(s, uid=B, name="Bea circle")
    post(s, f"/api/circles/{other}/join", {}, A)
    post(s, "/api/blocks", {"handle": "cy_c"}, A)
    post(s, "/api/follows/bea", {}, A)
    r = post(s, "/api/identity/erase", {"confirm": True}, A)
    assert r.status_code == 200, r.text
    for table, where in (("follows", f"follower_id = '{A}' or followee_id = '{A}'"),
                         ("connections", f"user_a = '{A}' or user_b = '{A}'"),
                         ("circle_members", f"user_id = '{A}'"), ("circles", f"owner_id = '{A}'"),
                         ("notifications", f"user_id = '{A}' or actor_id = '{A}'"),
                         ("public_profiles", f"user_id = '{A}'")):  # fmt: skip
        assert count(s, table, where) == 0, table
    assert count(s, "blocks", f"blocker_id = '{A}'") == 1  # erasing cannot undo a block
    assert get(s, f"/api/circles/{cid}", B).status_code == 404
    assert count(s, "circles", f"owner_id = '{B}'") == 1  # someone else's circle stays
    assert count(s, "social_events", f"user_id = '{A}'") > 0  # and limits are not reset


def test_deleting_an_account_row_cascades_everything(trio):
    s = trio
    post(s, "/api/follows/bea", {}, A)
    new_circle(s)
    s.admin.execute("delete from auth.users where id = %s", [A])
    for table in ("follows", "circles", "circle_members", "notifications", "social_events"):
        assert count(s, table) == 0, table


def test_social_responses_never_contain_identity_internals(trio):
    s = trio
    post(s, "/api/follows/bea", {}, A)
    post(s, "/api/connections", {"handle": "cy_c"}, A)
    cid = new_circle(s)
    post(s, f"/api/circles/{cid}/join", {}, B)
    blob = json.dumps([
        discover(s, B), people(s, "following"), people(s, "requests_out"), notices(s, B), notices(s, C),
        circle(s, cid, B), get(s, "/api/circles", B).json(), get(s, "/api/circles/discover", C).json(),
    ])  # fmt: skip
    for bad in PRIVATE + (str(A), str(B), str(C), "owner_id", "user_id", "actor_id"):
        assert bad not in blob, bad
