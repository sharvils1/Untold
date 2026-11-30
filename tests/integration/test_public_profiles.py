"""Public identity profiles on real PostgreSQL (Supabase shim) with locally signed JWTs, a FAKE
image provider and a FAKE image store (spec 09). Every identity statement here is TEST-AUTHORED.
NOT real Supabase, NOT real OpenAI."""

import json
import uuid

import psycopg
import pytest
from test_avatars_api import av, ok  # noqa: F401
from test_cards_ai_api import ai, attrs  # noqa: F401
from test_cards_api import made, rich  # noqa: F401
from test_identity_api import A, B, count, get, h, identity, patch, post, stack, two_sources  # noqa: F401

from app.profiles.handles import RESERVED_HANDLES, validate_handle

ME = "/api/me/public-profile"
PUB = "/api/public/profiles"

# Words that only exist in private places: evidence text, provider names, source ids.
PRIVATE_MARKERS = ("Evidence for", "chatgpt", "claude", "extraction", "discovery", "provenance")


def put(s, path, body, uid=A):
    return s.client.put(path, json=body, headers=h(uid))


def claim(s, handle="ghostwriter", uid=A):
    r = put(s, f"{ME}/handle", {"handle": handle}, uid)
    assert r.status_code == 200, r.text
    return r.json()


def make_public(s, label=None, uid=A):
    """Mark attributes public the way a user does (spec 05). Returns the attributes changed."""
    changed = []
    for a in identity(s, uid)["attributes"]:
        if label is not None and a["label"] != label:
            continue
        r = patch(
            s,
            f"/api/identity/attributes/{a['id']}",
            {"expected_version": a["version"], "visibility": "public", "confirm_public": True},
            uid,
        )
        assert r.status_code == 200, r.text
        changed.append(r.json())
    return changed


def choices(**over):
    return {"show_display_name": False, "show_introduction": False, "show_interests": False,
            "card_ids": [], "avatar_id": None} | over  # fmt: skip


def preview(s, ch, uid=A):
    r = post(s, f"{ME}/preview", ch, uid)
    assert r.status_code == 200, r.text
    return r.json()


def publish(s, ch, uid=A, confirm=True, hash_=None):
    p = preview(s, ch, uid)
    return post(
        s,
        f"{ME}/publish",
        {"choices": ch, "preview_hash": hash_ or p["preview_hash"], "confirm": confirm},
        uid,
    )


def go_public(s, ch=None, handle="ghostwriter", uid=A):
    claim(s, handle, uid)
    r = publish(s, ch or choices(), uid)
    assert r.status_code == 200, r.text
    return r.json()


def visit(s, handle="ghostwriter", **headers):
    return s.client.get(f"{PUB}/{handle}", headers=headers)  # no credentials at all


def all_text(value) -> str:
    return json.dumps(value)


@pytest.fixture
def site(rich):
    """A user with five identity statements, two of them made public, and a handle."""
    s = rich
    make_public(s, "Folklore")
    make_public(s, "Night walks")
    return s


# ---- access control --------------------------------------------------------------------------
def test_owner_endpoints_need_authentication(stack):
    for method, path in (
        ("get", ME), ("put", f"{ME}/handle"), ("post", f"{ME}/preview"),
        ("post", f"{ME}/publish"), ("post", f"{ME}/unpublish"),
    ):  # fmt: skip
        assert getattr(stack.client, method)(path).status_code == 401, path


def test_public_endpoints_need_no_authentication_and_unknown_is_404(stack):
    r = visit(stack, "nobody_here")
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert r.headers["cache-control"] == "no-store"


def test_unknown_unpublished_and_invalid_handles_are_indistinguishable(site):
    claim(site, "quietone")  # claimed, never published
    answers = {h_: visit(site, h_) for h_ in ("quietone", "never_claimed", "UPPER", "a", "x" * 40)}
    bodies = {(r.status_code, r.text, r.headers["cache-control"]) for r in answers.values()}
    assert len(bodies) == 1 and next(iter(bodies))[0] == 404


def test_unpublished_profile_returns_no_private_information(site):
    claim(site)
    r = visit(site)
    assert r.status_code == 404
    assert "folklore" not in r.text.lower() and "ghostwriter" not in r.text


def test_a_new_profile_is_private_by_default(site):
    state = claim(site)
    assert state["published"] is False and state["published_at"] is None
    assert state["choices"] == choices()
    assert count(site, "public_profile_cards") == 0


# ---- handles ---------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad", ["ab", "x" * 25, "Has_Caps", "with-dash", "sp ace", "émile", "", "a/b"]
)
def test_invalid_handles_are_rejected(stack, bad):
    r = put(stack, f"{ME}/handle", {"handle": bad})
    assert r.status_code == 422, bad
    assert count(stack, "public_profiles") == 0


@pytest.mark.parametrize("word", ["admin", "api", "untold", "u", "haunted_mirror", "sign_in"])
def test_reserved_handles_are_rejected(stack, word):
    if len(word) < 3:  # too short to be a handle anyway; still never claimable
        assert put(stack, f"{ME}/handle", {"handle": word}).status_code == 422
        return
    r = put(stack, f"{ME}/handle", {"handle": word})
    assert r.status_code == 422 and r.json()["code"] == "reserved_handle"


def test_reserved_list_in_the_api_equals_the_database(stack):
    rows = stack.admin.execute("select handle from public.reserved_handles").fetchall()
    assert {r[0] for r in rows} == set(RESERVED_HANDLES)


def test_the_database_refuses_a_reserved_handle_even_if_the_api_is_bypassed(stack):
    with pytest.raises(psycopg.errors.CheckViolation):
        stack.admin.execute(
            "insert into public.public_profiles (user_id, handle) values (%s, 'Admin')", [A]
        )
    with pytest.raises(psycopg.errors.CheckViolation):
        stack.admin.execute(
            "insert into public.public_profiles (user_id, handle) values (%s, 'moderator')", [A]
        )


def test_handles_are_unique_and_the_second_claimant_is_told_so(stack):
    claim(stack, "taken_name", A)
    r = put(stack, f"{ME}/handle", {"handle": "taken_name"}, B)
    assert r.status_code == 409 and r.json()["code"] == "handle_taken"
    assert count(stack, "public_profiles") == 1
    assert claim(stack, "taken_name", A)["handle"] == "taken_name"  # idempotent for the owner


def test_an_owner_may_change_an_unpublished_handle_and_the_old_one_is_released(site):
    claim(site, "first_pick")
    claim(site, "second_pick")
    assert claim(site, "first_pick", B)["handle"] == "first_pick"  # released, so B can have it


def test_a_published_handle_cannot_change(site):
    go_public(site, choices(show_interests=True), "stays_put")
    r = put(site, f"{ME}/handle", {"handle": "moves_away"})
    assert r.status_code == 409 and r.json()["code"] == "handle_locked"
    assert visit(site, "stays_put").status_code == 200


def test_the_database_freezes_a_published_handle(site):
    go_public(site, choices(show_interests=True), "frozen_one")
    with pytest.raises(psycopg.errors.CheckViolation):
        site.admin.execute("update public.public_profiles set handle = 'other_one'")


# ---- ownership --------------------------------------------------------------------------------
def test_no_request_can_name_another_user(stack):
    r = put(stack, f"{ME}/handle", {"handle": "valid_name", "user_id": str(B)})
    assert r.status_code == 422
    r = post(stack, f"{ME}/preview", choices() | {"user_id": str(B)})
    assert r.status_code == 422


def test_one_user_cannot_publish_or_unpublish_another(site):
    go_public(site, choices(show_interests=True), "owner_a")
    claim(site, "owner_b", B)
    assert post(site, f"{ME}/unpublish", {}, B).status_code == 200  # only B's own row
    assert visit(site, "owner_a").status_code == 200
    assert visit(site, "owner_b").status_code == 404


def test_choosing_another_users_card_is_refused(made):
    s, _ = made
    cards = get(s, "/api/cards").json()["cards"]
    claim(s, "mine_only", B)
    p = preview(s, choices(card_ids=[cards[0]["id"]]), B)
    assert p["blocked_cards"][0]["reason"] == "not_found" and p["can_publish"] is False
    assert p["body"]["cards"] == []


def test_choosing_another_users_avatar_is_refused(av):
    s, _, _ = av
    mine = ok(s)["id"]
    claim(s, "avatar_thief", B)
    p = preview(s, choices(avatar_id=mine), B)
    assert p["avatar_unavailable"] is True and p["body"]["has_avatar"] is False


def test_anon_has_no_table_access_and_cannot_call_the_builder(stack):
    go = stack.admin
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with go.transaction():
            go.execute("set local role anon")
            go.execute("select * from public.public_profiles")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with go.transaction():
            go.execute("set local role anon")
            go.execute("select public.public_profile_build(%s, '{}'::jsonb)", [A])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with go.transaction():
            go.execute("set local role authenticated")
            go.execute("select public.public_profile_build(%s, '{}'::jsonb)", [A])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with go.transaction():
            go.execute("set local role anon")
            go.execute("select * from public.reserved_handles")


def test_rls_hides_other_users_publication_rows(site):
    claim(site, "visible_a", A)
    claim(site, "visible_b", B)
    with site.admin.transaction():
        site.admin.execute("set local role authenticated")
        site.admin.execute("select set_config('request.jwt.claims', %s, true)",
                           [json.dumps({"sub": str(B), "role": "authenticated"})])  # fmt: skip
        rows = site.admin.execute("select handle from public.public_profiles").fetchall()
        updated = site.admin.execute(
            "update public.public_profiles set show_interests = true where handle = 'visible_a'"
        ).rowcount
        site.admin.execute("reset role")
    assert rows == [("visible_b",)] and updated == 0


# ---- publication and confirmation -------------------------------------------------------------
def test_publishing_needs_a_handle_first(site):
    p = preview(site, choices(show_interests=True))
    r = post(site, f"{ME}/publish", {"choices": choices(show_interests=True),
                                     "preview_hash": p["preview_hash"], "confirm": True})  # fmt: skip
    assert r.status_code == 422 and r.json()["code"] == "handle_required"


def test_publishing_without_confirmation_publishes_nothing(site):
    claim(site)
    r = publish(site, choices(show_interests=True), confirm=False)
    assert r.status_code == 422 and r.json()["code"] == "confirmation_required"
    assert visit(site).status_code == 404


def test_a_stale_preview_hash_publishes_nothing(site):
    claim(site)
    r = publish(site, choices(), hash_="0" * 64)
    assert r.status_code == 409 and r.json()["code"] == "stale_preview"
    assert visit(site).status_code == 404


def test_the_identity_changing_between_preview_and_publish_is_caught(site):
    claim(site)
    ch = choices()
    p = preview(site, ch)
    make_public(site, "Maps")  # one more statement becomes eligible after the user looked
    r = post(
        site, f"{ME}/publish", {"choices": ch, "preview_hash": p["preview_hash"], "confirm": True}
    )
    assert r.status_code == 409 and r.json()["code"] == "stale_preview"
    assert visit(site).status_code == 404


def test_an_empty_profile_cannot_be_published(rich):
    claim(rich)  # nothing public, nothing chosen
    r = publish(rich, choices())
    assert r.status_code == 422 and r.json()["code"] == "nothing_to_publish"


def test_publishing_never_changes_attribute_visibility(site):
    before = {a["id"]: a["visibility"] for a in identity(site)["attributes"]}
    go_public(site)
    assert {a["id"]: a["visibility"] for a in identity(site)["attributes"]} == before
    assert sum(v == "public" for v in before.values()) == 2


def test_preview_matches_exactly_what_a_visitor_receives(site):
    ch = choices(show_display_name=True, show_interests=True)
    site.admin.execute(
        "update public.profiles set display_name = 'Ghost Writer', introduction = 'I write at night.', interests = '{music,books}' where user_id = %s",
        [A],
    )
    claim(site)
    p = preview(site, ch)
    go_public(site, ch)
    seen = visit(site).json()
    assert {k: v for k, v in seen.items() if k != "published_at"} == p["body"]
    assert p["withheld"]["attributes"] == 2  # the two other statements stay private


# ---- what is public ---------------------------------------------------------------------------
def test_only_public_attributes_appear_and_fields_are_an_allowlist(site):
    go_public(site)
    body = visit(site).json()
    assert set(body) == {"handle", "display_name", "introduction", "interests", "attributes",
                         "cards", "has_avatar", "published_at"}  # fmt: skip
    assert {a["label"] for a in body["attributes"]} == {"Folklore", "Night walks"}
    assert all(set(a) == {"id", "category", "label", "value"} for a in body["attributes"])
    text = all_text(body)
    for private in ("Maps", "Write a novel", str(A)) + PRIVATE_MARKERS:
        assert private not in text, private
    assert body["display_name"] is None and body["introduction"] is None
    assert body["interests"] == [] and body["has_avatar"] is False


def test_profile_fields_are_shown_only_when_chosen(site):
    site.admin.execute(
        "update public.profiles set display_name = 'Ghost Writer', introduction = 'I write at night.', interests = '{music,books}' where user_id = %s",
        [A],
    )
    go_public(site, choices(show_display_name=True))
    body = visit(site).json()
    assert body["display_name"] == "Ghost Writer"
    assert body["introduction"] is None and body["interests"] == []
    r = publish(site, choices(show_introduction=True, show_interests=True))
    assert r.status_code == 200
    body = visit(site).json()
    assert body["display_name"] is None
    assert body["introduction"] == "I write at night."
    assert [i["id"] for i in body["interests"]] == ["music", "books"]
    assert "@" not in all_text(body)  # no email


def test_a_sensitive_introduction_is_left_out(site):
    site.admin.execute(
        "update public.profiles set introduction = 'A devout christian.' where user_id = %s", [A]
    )
    p = preview(site, choices(show_introduction=True))
    assert p["body"]["introduction"] is None and "introduction_withheld" in p["notes"]
    go_public(site, choices(show_introduction=True))
    assert visit(site).json()["introduction"] is None


def test_downgrading_an_attribute_removes_it_on_the_next_request(site):
    go_public(site)
    a = next(a for a in identity(site)["attributes"] if a["label"] == "Folklore")
    r = patch(site, f"/api/identity/attributes/{a['id']}",
              {"expected_version": a["version"], "visibility": "private"})  # fmt: skip
    assert r.status_code == 200
    labels = {x["label"] for x in visit(site).json()["attributes"]}
    assert labels == {"Night walks"}


def test_removing_or_editing_an_attribute_takes_it_off_the_page(site):
    go_public(site)
    a = next(a for a in identity(site)["attributes"] if a["label"] == "Night walks")
    r = post(site, f"/api/identity/attributes/{a['id']}/remove", {"expected_version": a["version"]})
    assert r.status_code == 200
    assert {x["label"] for x in visit(site).json()["attributes"]} == {"Folklore"}
    b = next(a for a in identity(site)["attributes"] if a["label"] == "Folklore")
    r = patch(site, f"/api/identity/attributes/{b['id']}",
              {"expected_version": b["version"], "value": "Rewritten wording."})  # fmt: skip
    assert r.status_code == 200  # spec 05: new wording resets to private
    assert visit(site).status_code == 200
    assert visit(site).json()["attributes"] == []


def test_a_rejected_or_deleted_source_hides_the_attribute_but_not_the_page(site):
    go_public(site)
    folk = next(a for a in identity(site)["attributes"] if a["label"] == "Folklore")
    site.admin.execute("alter table public.discoveries disable trigger user")
    try:
        site.admin.execute(
            "update public.discoveries set status = 'rejected' where id in (select discovery_id"
            " from public.identity_attribute_sources where attribute_id = %s)", [folk["id"]],
        )  # fmt: skip
    finally:
        site.admin.execute("alter table public.discoveries enable trigger user")
    labels = {x["label"] for x in visit(site).json()["attributes"]}
    assert labels == {"Night walks"}
    assert "Evidence for" not in visit(site).text


# ---- cards ------------------------------------------------------------------------------------
def card_of(made_, label):
    s, body = made_
    cards = get(s, "/api/cards").json()["cards"]
    return next(c for c in cards if any(cl["label"] == label for cl in c["content"]["claims"]))


def test_a_card_with_non_public_claims_cannot_be_chosen(made):
    s, _ = made
    card = get(s, "/api/cards").json()["cards"][0]
    claim(s)
    p = preview(s, choices(card_ids=[card["id"]], show_interests=True))
    assert p["blocked_cards"] and p["blocked_cards"][0]["reason"] == "not_public"
    assert p["blocked_cards"][0]["blocked_labels"]
    r = publish(s, choices(card_ids=[card["id"]]))
    assert r.status_code == 422 and r.json()["code"] == "card_not_publishable"
    assert visit(s).status_code == 404


def test_a_chosen_card_appears_with_an_allowlisted_shape(made):
    s, _ = made
    make_public(s)  # every statement public
    cards = get(s, "/api/cards").json()["cards"]
    pick = cards[0]
    go_public(s, choices(card_ids=[pick["id"]]))
    body = visit(s).json()
    assert len(body["cards"]) == 1
    card = body["cards"][0]
    assert set(card) == {"id", "lens", "title", "description", "claims", "art"}
    assert set(card["art"]) == {"palette", "motif", "composition", "seed"}
    assert all(set(c) == {"category", "label", "value", "kind"} for c in card["claims"])
    text = all_text(body)
    for private in PRIVATE_MARKERS + ("attribute_id", "title_source", "provenance", "identity_hash",
                                      "content_hash", "snapshot", str(A)):  # fmt: skip
        assert private not in text, private


def test_cards_not_chosen_stay_off_the_page(made):
    s, _ = made
    make_public(s)
    cards = get(s, "/api/cards").json()["cards"]
    assert len(cards) >= 2
    go_public(s, choices(card_ids=[cards[0]["id"]]))
    assert [c["id"] for c in visit(s).json()["cards"]] == [cards[0]["id"]]


def test_a_card_hides_whole_when_one_claim_stops_being_public(made):
    s, _ = made
    make_public(s)
    card = get(s, "/api/cards").json()["cards"][0]
    go_public(s, choices(card_ids=[card["id"]]))
    victim = card["content"]["claims"][0]
    a = next(a for a in identity(s)["attributes"] if a["id"] == victim["attribute_id"])
    r = patch(s, f"/api/identity/attributes/{a['id']}",
              {"expected_version": a["version"], "visibility": "private"})  # fmt: skip
    assert r.status_code == 200
    body = visit(s).json()
    assert body["cards"] == []
    assert all(x["id"] != a["id"] for x in body["attributes"])


def test_a_deleted_card_cannot_appear(made):
    s, _ = made
    make_public(s)
    card = get(s, "/api/cards").json()["cards"][0]
    go_public(s, choices(card_ids=[card["id"]]))
    assert s.client.delete(f"/api/cards/{card['id']}", headers=h()).status_code == 200
    assert visit(s).json()["cards"] == []
    assert count(s, "public_profile_cards") == 0


def test_card_choices_keep_their_order_and_are_limited(made):
    s, _ = made
    make_public(s)
    cards = get(s, "/api/cards").json()["cards"]
    ids = [c["id"] for c in cards][:3][::-1]
    go_public(s, choices(card_ids=ids))
    assert [c["id"] for c in visit(s).json()["cards"]] == ids
    too_many = [str(uuid.uuid4()) for _ in range(7)]
    assert post(s, f"{ME}/preview", choices(card_ids=too_many)).status_code == 422
    assert post(s, f"{ME}/preview", choices(card_ids=[ids[0], ids[0]])).status_code == 422


# ---- avatar -----------------------------------------------------------------------------------
def test_selecting_an_avatar_in_the_studio_does_not_publish_it(av):
    s, _, _ = av
    aid = ok(s)["id"]
    assert post(s, f"/api/avatars/{aid}/select", {}).status_code == 200
    s.admin.execute("update public.profiles set display_name = 'X Y' where user_id = %s", [A])
    go_public(s, choices(show_display_name=True))
    assert visit(s).json()["has_avatar"] is False
    assert s.client.get(f"{PUB}/ghostwriter/avatar").status_code == 404


def test_a_chosen_avatar_is_streamed_for_a_published_profile_only(av):
    s, _, store = av
    aid = ok(s)["id"]
    s.admin.execute("update public.profiles set display_name = 'X Y' where user_id = %s", [A])
    go_public(s, choices(show_display_name=True, avatar_id=aid))
    body = visit(s).json()
    assert body["has_avatar"] is True and aid not in all_text(body)
    assert not any(k for k in body if "path" in k or "url" in k)
    img = s.client.get(f"{PUB}/ghostwriter/avatar")
    assert img.status_code == 200 and img.headers["content-type"].startswith("image/")
    assert img.headers["cache-control"] == "no-cache" and img.content in [
        o[0] for o in store.objects.values()
    ]
    assert (
        s.client.get(
            f"{PUB}/ghostwriter/avatar", headers={"If-None-Match": img.headers["etag"]}
        ).status_code
        == 304
    )
    assert post(s, f"{ME}/unpublish", {}).status_code == 200
    assert s.client.get(f"{PUB}/ghostwriter/avatar").status_code == 404
    assert (
        s.client.get(
            f"{PUB}/ghostwriter/avatar", headers={"If-None-Match": img.headers["etag"]}
        ).status_code
        == 404
    )


def test_a_deleted_avatar_cannot_appear(av):
    s, _, _ = av
    aid = ok(s)["id"]
    s.admin.execute("update public.profiles set display_name = 'X Y' where user_id = %s", [A])
    go_public(s, choices(show_display_name=True, avatar_id=aid))
    assert s.client.delete(f"/api/avatars/{aid}", headers=h()).status_code == 200
    assert visit(s).json()["has_avatar"] is False
    assert s.client.get(f"{PUB}/ghostwriter/avatar").status_code == 404
    assert get(s, ME).json()["choices"]["avatar_id"] is None


def test_the_avatar_route_hides_storage_failures(av):
    s, _, store = av
    aid = ok(s)["id"]
    s.admin.execute("update public.profiles set display_name = 'X Y' where user_id = %s", [A])
    go_public(s, choices(show_display_name=True, avatar_id=aid))
    store.objects.clear()
    r = s.client.get(f"{PUB}/ghostwriter/avatar")
    assert r.status_code == 404 and "avatar-drafts" not in r.text


# ---- unpublishing, caching, revisions ---------------------------------------------------------
def test_unpublishing_takes_effect_immediately_and_keeps_the_handle(site):
    go_public(site, choices(show_interests=True))
    first = visit(site)
    assert first.status_code == 200
    r = post(site, f"{ME}/unpublish", {})
    assert r.status_code == 200 and r.json()["published"] is False
    gone = visit(site, **{"If-None-Match": first.headers["etag"]})
    assert gone.status_code == 404 and gone.headers["cache-control"] == "no-store"
    assert (
        put(site, f"{ME}/handle", {"handle": "ghostwriter"}, B).status_code == 409
    )  # still the owner's
    assert get(site, ME).json()["handle"] == "ghostwriter"


def test_publishing_again_needs_a_fresh_confirmation(site):
    go_public(site, choices(show_interests=True))
    post(site, f"{ME}/unpublish", {})
    r = post(
        site,
        f"{ME}/publish",
        {"choices": choices(show_interests=True), "preview_hash": "0" * 64, "confirm": True},
    )
    assert r.status_code == 409
    assert publish(site, choices(show_interests=True)).status_code == 200


def test_etag_and_revalidation(site):
    go_public(site)
    r = visit(site)
    assert r.headers["cache-control"] == "no-cache" and r.headers["etag"].startswith('"')
    assert "set-cookie" not in r.headers and r.headers["x-content-type-options"] == "nosniff"
    again = visit(site, **{"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304 and again.content == b""
    make_public(site, "Maps")
    changed = visit(site, **{"If-None-Match": r.headers["etag"]})
    assert changed.status_code == 200 and changed.headers["etag"] != r.headers["etag"]
    assert "Maps" in changed.text


def test_handle_lookup_is_case_insensitive_but_the_stored_handle_is_lowercase(site):
    go_public(site, choices(show_interests=True))
    assert visit(site, "GhostWriter").json()["handle"] == "ghostwriter"


def test_the_publication_revision_moves_on_every_change(site):
    first = claim(site)["revision"]
    go_public(site, choices(show_interests=True))
    mid = get(site, ME).json()["revision"]
    post(site, f"{ME}/unpublish", {})
    last = get(site, ME).json()["revision"]
    assert first < mid < last


def test_the_published_time_is_kept_across_updates(site):
    s = go_public(site, choices(show_interests=True))
    assert publish(site, choices(show_interests=True, show_display_name=True)).status_code == 200
    assert get(site, ME).json()["published_at"] == s["published_at"]


# ---- state, deletion --------------------------------------------------------------------------
def test_state_lists_candidates_with_blockers(made):
    s, _ = made
    state = get(s, ME).json()
    assert state["handle"] is None and state["published"] is False
    assert state["cards"] and all(c["publishable"] is False for c in state["cards"])
    assert all(c["blocked_labels"] for c in state["cards"])
    make_public(s)
    state = get(s, ME).json()
    assert all(c["publishable"] and c["blocked_labels"] == [] for c in state["cards"])


def test_erasing_the_identity_deletes_the_public_profile_and_releases_the_handle(site):
    go_public(site, choices(show_interests=True))
    r = post(site, "/api/identity/erase", {"confirm": True})
    assert r.status_code == 200, r.text
    assert visit(site).status_code == 404
    assert count(site, "public_profiles") == 0 and count(site, "public_profile_cards") == 0
    assert claim(site, "ghostwriter", B)["handle"] == "ghostwriter"


def test_erasing_one_users_identity_leaves_anothers_page(site):
    go_public(site, choices(show_interests=True), "stays_up")
    claim(site, "goes_away", B)
    s = site
    r = post(s, "/api/identity/erase", {"confirm": True}, B)
    assert r.status_code == 200
    assert visit(s, "stays_up").status_code == 200


def test_validate_handle_unit():
    assert validate_handle("ghost_writer1") == "ghost_writer1"
    for bad in ("Ghost", "ab", "admin", "has space"):
        with pytest.raises(Exception):  # noqa: B017 - ApiError
            validate_handle(bad)


def test_the_migration_can_be_applied_twice(db):
    from dbutil import apply_migration

    apply_migration(db, "0012_public_profiles.sql")
    assert db.execute("select count(*) from public.reserved_handles").fetchone()[0] == len(
        RESERVED_HANDLES
    )
