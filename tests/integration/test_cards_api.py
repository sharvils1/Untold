"""Cards API on real PostgreSQL (Supabase shim) with locally signed JWTs (spec 06).
Every source here is TEST-AUTHORED, not real assistant output. NOT real Supabase."""

import json
import logging
import uuid

import pytest
from test_identity_api import (  # noqa: F401  (fixtures are used by name)
    A,
    B,
    accept_and_promote,
    author,
    count,
    get,
    h,
    identity,
    patch,
    post,
    stack,
    two_sources,
)

IDENTITY_TABLES = ("attributes", "attribute_sources", "revisions", "attribute_history", "snapshots")


def delete(s, path, uid=A):
    return s.client.delete(path, headers=h(uid))


def rev(s, uid=A):
    return identity(s, uid)["revision"]


def generate(s, uid=A, expected=None):
    return post(s, "/api/cards/generate",
                {"expected_identity_revision": rev(s, uid) if expected is None else expected},
                uid)  # fmt: skip


def cards(s, uid=A):
    r = get(s, "/api/cards", uid)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def rich(two_sources):
    """Four promoted statements (one inferred) and one the user wrote."""
    s, _ = two_sources
    for key in ("interest/folklore", "interest/maps", "goal/novel"):
        assert accept_and_promote(s, key).status_code == 201
    assert author(s, "Night walks", "Walks at night to think.").status_code == 201
    return s


@pytest.fixture
def made(rich):
    r = generate(rich)
    assert r.status_code == 201, r.text
    return rich, r.json()


def tables(s):
    return {t: count(s, f"identity_{t}") for t in IDENTITY_TABLES}


def card_by_lens(body, lens):
    return next(c for c in body["created"] if c["lens"] == lens)


def test_authentication_is_required(stack):
    cid = uuid.uuid4()
    for method, path in (
        ("get", "/api/cards"), ("post", "/api/cards/generate"), ("get", f"/api/cards/{cid}"),
        ("get", f"/api/cards/{cid}/provenance"), ("get", f"/api/cards/{cid}/revisions"),
        ("get", f"/api/cards/{cid}/revisions/1"), ("patch", f"/api/cards/{cid}"),
        ("post", f"/api/cards/{cid}/regenerate"), ("delete", f"/api/cards/{cid}"),
    ):  # fmt: skip
        assert getattr(stack.client, method)(path).status_code == 401, path


# ---- not enough identity ---------------------------------------------------------------------


def test_an_empty_identity_is_honest_and_makes_nothing(stack):
    body = cards(stack)
    assert body["cards"] == [] and body["eligible_count"] == 0 and body["minimum"] == 2
    r = generate(stack, expected=0)
    assert r.status_code == 422 and r.json()["code"] == "insufficient_identity"
    assert count(stack, "cards") == 0


def test_one_attribute_is_not_enough(stack):
    assert author(stack).status_code == 201
    r = generate(stack)
    assert r.status_code == 422 and r.json()["code"] == "insufficient_identity"
    assert count(stack, "cards") == 0


def test_removed_attributes_do_not_count(stack):
    ids = [author(stack, f"Thing {i}", f"Value {i}.").json() for i in range(2)]
    r = post(stack, f"/api/identity/attributes/{ids[0]['id']}/remove", {"expected_version": 1})
    assert r.status_code == 200
    assert generate(stack).json()["code"] == "insufficient_identity"


# ---- generation ------------------------------------------------------------------------------


def test_generation_makes_distinct_private_cards_and_never_touches_the_identity(rich):
    before, before_identity = tables(rich), identity(rich)
    r = generate(rich)
    assert r.status_code == 201, r.text
    body = r.json()
    assert len(body["created"]) >= 3
    assert len({c["content"]["title"] for c in body["created"]}) == len(body["created"])
    assert all(c["visibility"] == "private" and c["revision"] == 1 and c["version"] == 1
               for c in body["created"])  # fmt: skip
    assert all(c["origin"] == "generated" and c["freshness"] == "current" for c in body["created"])
    assert tables(rich) == before and identity(rich) == before_identity


def test_generating_again_creates_nothing(made):
    s, first = made
    r = generate(s)
    assert r.status_code == 200 and r.json()["created"] == []
    assert r.json()["existing"] >= len(first["created"])
    assert count(s, "cards") == len(first["created"])


def test_generation_reports_what_it_left_for_later(rich):
    first = generate(rich).json()
    assert len(first["created"]) <= 6
    assert first["remaining"] >= 0


def test_a_stale_identity_revision_is_refused_before_anything_is_made(rich):
    r = generate(rich, expected=rev(rich) - 1)
    assert r.status_code == 409 and r.json()["code"] == "stale_identity"
    assert count(rich, "cards") == 0


def test_every_card_records_the_identity_revision_and_hash_it_was_made_from(rich):
    r = generate(rich).json()
    current = rev(rich)
    snap = post(rich, "/api/identity/snapshots", {"expected_revision": current})
    assert snap.status_code == 201
    for c in r["created"]:
        assert c["identity_revision"] == current
        assert c["identity_hash"] == snap.json()["snapshot"]["content_hash"]
        assert c["snapshot_id"] is None  # no snapshot existed then, and none was made for it


def test_a_card_links_to_an_existing_snapshot_with_the_same_hash(rich):
    snap = post(rich, "/api/identity/snapshots", {"expected_revision": rev(rich)}).json()
    created = generate(rich).json()["created"]
    assert {c["snapshot_id"] for c in created} == {snap["snapshot"]["id"]}
    assert count(rich, "identity_snapshots") == 1


def test_claims_are_exactly_the_users_confirmed_statements(made):
    s, body = made
    live = {a["id"]: a for a in identity(s)["attributes"]}
    for c in body["created"]:
        for claim in c["content"]["claims"]:
            a = live[claim["attribute_id"]]
            assert (claim["label"], claim["value"]) == (a["label"], a["value"])
            assert claim["basis"] == a["basis"]
            expected = ("stated" if a["basis"] == "user_stated"
                        else "inferred" if a["basis"] == "inferred" else "observed")  # fmt: skip
            assert claim["kind"] == expected


def test_inferred_claims_are_marked_inferred(made):
    s, body = made
    maps = [cl for c in body["created"] for cl in c["content"]["claims"] if cl["label"] == "Maps"]
    assert maps and all(cl["kind"] == "inferred" for cl in maps)
    for c in body["created"]:
        claims = c["content"]["claims"]
        if any(cl["kind"] == "inferred" for cl in claims) and not all(
            cl["kind"] == "inferred" for cl in claims
        ):
            assert "maps" not in c["content"]["description"].lower()


def test_no_evidence_provider_or_source_text_reaches_a_card(made):
    s, body = made
    text = json.dumps(body).lower()
    for forbidden in ("evidence for", "claude", "chatgpt", "quote", "discovery", "extraction",
                      "sources", "run_id", "decision"):  # fmt: skip
        assert forbidden not in text, forbidden
    detail = get(s, f"/api/cards/{body['created'][0]['id']}").text.lower()
    assert "evidence for" not in detail and "claude" not in detail


def test_removed_attributes_never_appear_on_new_cards(rich):
    gone = next(a for a in identity(rich)["attributes"] if a["label"] == "Night walks")
    assert post(rich, f"/api/identity/attributes/{gone['id']}/remove",
                {"expected_version": gone["version"]}).status_code == 200  # fmt: skip
    text = json.dumps(generate(rich).json())
    assert "Night walks" not in text and gone["id"] not in text


def test_card_limit(made):
    s, _ = made
    existing = count(s, "cards")
    for i in range(existing, 24):
        cid = s.admin.execute(
            "insert into public.cards (user_id, concept_key, lens) values"
            " (%s, %s, 'spotlight') returning id",
            [A, f"{i:064x}"],
        ).fetchone()[0]
        claim = {
            "attribute_id": str(uuid.uuid4()),
            "category": "custom",
            "label": "L",
            "value": "V",
            "kind": "stated",
            "basis": "user_stated",
            "confidence": None,
        }
        s.admin.execute(
            "insert into public.card_revisions (user_id, card_id, revision, origin, identity_revision,"
            " identity_hash, variant, content, content_hash) values (%s, %s, 1, 'generated', 1,"
            " %s, 0, %s::jsonb, %s)",
            [A, cid, "a" * 64, json.dumps({"format": 1, "claims": [claim]}), "b" * 64],
        )
    assert author(s, "A new thing", "Something new.").status_code == 201
    r = generate(s)
    assert r.status_code == 409 and r.json()["code"] == "card_limit"


# ---- ownership -------------------------------------------------------------------------------


def test_another_users_cards_are_invisible_on_every_route(made):
    s, body = made
    cid = body["created"][0]["id"]
    assert cards(s, B)["cards"] == []
    for method, path, payload in (
        ("get", f"/api/cards/{cid}", None),
        ("get", f"/api/cards/{cid}/provenance", None),
        ("get", f"/api/cards/{cid}/revisions", None),
        ("get", f"/api/cards/{cid}/revisions/1", None),
        ("patch", f"/api/cards/{cid}", {"expected_version": 1, "title": "Mine now"}),
        ("post", f"/api/cards/{cid}/regenerate",
         {"expected_version": 1, "expected_identity_revision": 0}),
        ("delete", f"/api/cards/{cid}", None),
    ):  # fmt: skip
        kw = {"json": payload} if payload else {}
        r = getattr(s.client, method)(path, headers=h(B), **kw)
        assert r.status_code == 404 and r.json()["code"] == "not_found", (method, path)
    assert get(s, f"/api/cards/{cid}").status_code == 200
    assert count(s, "card_revisions") == len(body["created"])


def test_generation_for_one_user_does_not_use_anothers_identity(rich):
    assert author(rich, "Bee thing", "B writes about bees.", uid=B).status_code == 201
    assert author(rich, "Bee two", "B also writes about hives.", uid=B).status_code == 201
    mine = generate(rich).json()
    theirs = generate(rich, uid=B).json()
    assert "Bee" not in json.dumps(mine) and "Folklore" not in json.dumps(theirs)
    assert {c["id"] for c in mine["created"]}.isdisjoint({c["id"] for c in theirs["created"]})


# ---- freshness and regeneration ---------------------------------------------------------------


def edit_attr(s, label, value):
    a = next(a for a in identity(s)["attributes"] if a["label"] == label)
    r = patch(
        s, f"/api/identity/attributes/{a['id']}", {"expected_version": a["version"], "value": value}
    )
    assert r.status_code == 200, r.text
    return a["id"]


def regen(s, card, **over):
    body = {"expected_version": card["version"], "expected_identity_revision": rev(s)} | over
    return post(s, f"/api/cards/{card['id']}/regenerate", body)


def test_a_card_becomes_outdated_when_its_attribute_changes_and_nothing_follows_silently(made):
    s, body = made
    card = card_by_lens(body, "spotlight")
    label = card["content"]["claims"][0]["label"]
    attr_id = edit_attr(s, label, "A different value now.")
    now = get(s, f"/api/cards/{card['id']}").json()
    assert now["freshness"] == "outdated" and now["claim_states"][attr_id] == "changed"
    assert now["content"] == card["content"] and now["revision"] == 1  # frozen
    assert now["identity_revision"] < rev(s)


def test_regeneration_needs_the_current_identity_revision_and_card_version(made):
    s, body = made
    card = body["created"][0]
    edit_attr(s, "Night walks", "Walks at dusk.")
    stale = post(s, f"/api/cards/{card['id']}/regenerate",
                 {"expected_version": 1, "expected_identity_revision": rev(s) - 1})  # fmt: skip
    assert stale.status_code == 409 and stale.json()["code"] == "stale_identity"
    old = post(s, f"/api/cards/{card['id']}/regenerate",
               {"expected_version": 9, "expected_identity_revision": rev(s)})  # fmt: skip
    assert old.status_code == 409 and old.json()["code"] == "stale_card"
    assert len(get(s, f"/api/cards/{card['id']}/revisions").json()) == 1


def test_regeneration_moves_the_card_to_the_current_identity(made):
    s, body = made
    card = next(c for c in body["created"]
                if any(cl["label"] == "Night walks" for cl in c["content"]["claims"]))  # fmt: skip
    edit_attr(s, "Night walks", "Walks at dusk.")
    r = regen(s, card)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "created" and out["dropped"] == []
    new = out["card"]
    assert new["revision"] == 2 and new["version"] == 2 and new["origin"] == "regenerated"
    assert (
        new["identity_revision"] == rev(s) and new["identity_revision"] > card["identity_revision"]
    )
    assert new["identity_hash"] != card["identity_hash"] and new["freshness"] == "current"
    assert "Walks at dusk." in json.dumps(new["content"])
    # the old revision is untouched
    first = get(s, f"/api/cards/{card['id']}/revisions/1").json()
    assert (
        first["content"] == card["content"]
        and first["identity_revision"] == card["identity_revision"]
    )


def test_regeneration_is_deterministic_and_idempotent(made):
    s, body = made
    card = body["created"][0]
    first = regen(s, card, variant=3).json()
    assert first["status"] == "created" and first["card"]["variant"] == 3
    again = regen(s, first["card"], variant=3).json()
    assert (
        again["status"] == "unchanged"
        and again["card"]["content_hash"] == first["card"]["content_hash"]
    )
    assert again["card"]["revision"] == 2
    # a fresh card on another identical identity would hash the same: the engine is pure
    other = regen(s, again["card"], variant=3).json()
    assert other["status"] == "unchanged"
    back = regen(s, again["card"], variant=0).json()
    assert back["card"]["content_hash"] == card["content_hash"]  # variant 0 is the original


def test_default_variant_advances_and_changes_the_card(made):
    s, body = made
    card = next(c for c in body["created"] if len(c["content"]["claims"]) >= 2)
    out = regen(s, card).json()
    assert out["card"]["variant"] == 1
    assert out["card"]["content"]["claims"][0] != card["content"]["claims"][0]


def test_removed_claims_are_dropped_and_a_card_with_none_left_cannot_regenerate(made):
    s, body = made
    multi = next(c for c in body["created"] if len(c["content"]["claims"]) >= 2)
    victim = multi["content"]["claims"][0]
    a = next(a for a in identity(s)["attributes"] if a["id"] == victim["attribute_id"])
    post(s, f"/api/identity/attributes/{a['id']}/remove", {"expected_version": a["version"]})
    now = get(s, f"/api/cards/{multi['id']}").json()
    assert now["freshness"] == "outdated" and now["claim_states"][a["id"]] == "removed"
    out = regen(s, now, variant=0).json()
    assert out["dropped"] == [a["id"]]
    assert victim["label"] not in json.dumps(out["card"]["content"])
    spot = next(c for c in body["created"] if c["lens"] == "spotlight"
                and c["content"]["claims"][0]["attribute_id"] != a["id"])  # fmt: skip
    only = spot["content"]["claims"][0]
    b = next(x for x in identity(s)["attributes"] if x["id"] == only["attribute_id"])
    post(s, f"/api/identity/attributes/{b['id']}/remove", {"expected_version": b["version"]})
    r = regen(s, get(s, f"/api/cards/{spot['id']}").json())
    assert r.status_code == 422 and r.json()["code"] == "claims_unavailable"


def test_regeneration_keeps_the_users_own_words_unless_told_otherwise(made):
    s, body = made
    card = body["created"][0]
    mine = patch(
        s, f"/api/cards/{card['id']}", {"expected_version": 1, "title": "My own name"}
    ).json()
    kept = regen(s, mine, variant=2).json()["card"]
    assert kept["content"]["title"] == "My own name" and kept["content"]["title_source"] == "user"
    replaced = regen(s, kept, variant=2, replace_my_text=True).json()["card"]
    assert (
        replaced["content"]["title"] != "My own name"
        and replaced["content"]["title_source"] == "engine"
    )


# ---- editing ---------------------------------------------------------------------------------


def test_editing_writes_a_new_revision_and_keeps_the_old_one(made):
    s, body = made
    card = next(c for c in body["created"] if len(c["content"]["claims"]) >= 2)
    claim_ids = [c["attribute_id"] for c in card["content"]["claims"]]
    r = patch(s, f"/api/cards/{card['id']}",
              {"expected_version": 1, "title": "A title I chose", "description": "In my words.",
               "claim_ids": claim_ids[:1], "art": {"palette": "bone", "motif": "moon"}})  # fmt: skip
    assert r.status_code == 200, r.text
    new = r.json()
    c = new["content"]
    assert (new["revision"], new["version"], new["origin"]) == (2, 2, "edited")
    assert (c["title"], c["title_source"], c["description"], c["description_source"]) == (
        "A title I chose", "user", "In my words.", "user")  # fmt: skip
    assert [x["attribute_id"] for x in c["claims"]] == claim_ids[:1]
    assert (c["art"]["palette"], c["art"]["motif"], c["art"]["source"]) == ("bone", "moon", "user")
    assert new["identity_revision"] == card["identity_revision"]  # an edit does not re-read
    assert new["identity_hash"] == card["identity_hash"]
    revisions = get(s, f"/api/cards/{card['id']}/revisions").json()
    assert [r["revision"] for r in revisions] == [2, 1]
    assert get(s, f"/api/cards/{card['id']}/revisions/1").json()["content"] == card["content"]


def test_editing_never_changes_the_identity(made):
    s, body = made
    before = identity(s)
    patch(s, f"/api/cards/{body['created'][0]['id']}", {"expected_version": 1, "title": "Changed"})
    assert identity(s) == before


def test_edit_guards(made):
    s, body = made
    card = body["created"][0]
    path = f"/api/cards/{card['id']}"
    r = patch(s, path, {"expected_version": 5, "title": "x"})
    assert r.status_code == 409 and r.json()["code"] == "stale_card"
    r = patch(s, path, {"expected_version": 1})
    assert r.status_code == 422 and r.json()["code"] == "no_change"
    r = patch(s, path, {"expected_version": 1, "title": card["content"]["title"]})
    assert r.status_code == 200  # the user claims the same words: now user-sourced
    r = patch(s, path, {"expected_version": 2, "title": card["content"]["title"]})
    assert r.status_code == 422 and r.json()["code"] == "no_change"
    for bad in (
        {"title": "x" * 61}, {"title": "two\nlines"}, {"title": "  "},
        {"description": "x" * 241}, {"title": "I am deeply religious"},
        {"title": f"key {SECRET}"}, {"art": {"palette": "neon"}}, {"art": {"motif": "x"}},
        {"claim_ids": []}, {"claim_ids": [str(uuid.uuid4())]},
        {"visibility": "public"}, {"user_id": str(B)},
    ):  # fmt: skip
        r = patch(s, path, {"expected_version": 2} | bad)
        assert r.status_code in (400, 422), (bad, r.text)
    assert get(s, path).json()["version"] == 2


SECRET = "sk-" + "a1b2c3d4e5f6g7h8i9j0k1l2m3"


def test_card_text_is_never_logged(made, caplog):
    s, body = made
    caplog.set_level(logging.DEBUG)
    card = body["created"][0]
    patch(s, f"/api/cards/{card['id']}", {"expected_version": 1, "title": "Quetzal lantern"})
    get(s, f"/api/cards/{card['id']}")
    regen(s, get(s, f"/api/cards/{card['id']}").json())
    logged = " ".join(r.getMessage() for r in caplog.records).lower()
    for word in ("quetzal", "folklore", "night walks", "walks at night"):
        assert word not in logged


# ---- provenance ------------------------------------------------------------------------------


def test_provenance_is_live_owner_only_evidence(made):
    s, body = made
    card = next(c for c in body["created"]
                if any(cl["label"] == "Folklore" for cl in c["content"]["claims"]))  # fmt: skip
    prov = get(s, f"/api/cards/{card['id']}/provenance").json()
    by_id = {c["attribute_id"]: c for c in prov["claims"]}
    folk = by_id[
        next(c["attribute_id"] for c in card["content"]["claims"] if c["label"] == "Folklore")
    ]
    assert folk["state"] == "current" and folk["support"] == "supported" and folk["sources"]
    assert {src["provider"] for src in folk["sources"]} == {"claude", "chatgpt"}
    assert all(src["evidence"] for src in folk["sources"])
    assert get(s, f"/api/cards/{card['id']}/provenance", B).status_code == 404


def test_provenance_of_a_user_written_claim_has_no_sources(rich):
    body = generate(rich).json()
    card = next(c for c in body["created"]
                if any(cl["label"] == "Night walks" for cl in c["content"]["claims"]))  # fmt: skip
    prov = get(rich, f"/api/cards/{card['id']}/provenance").json()
    mine = next(c for c, cl in zip(prov["claims"], card["content"]["claims"], strict=True)
                if cl["label"] == "Night walks")  # fmt: skip
    assert mine["support"] == "authored" and mine["sources"] == []


# ---- deletion --------------------------------------------------------------------------------


def test_deleting_a_card_removes_its_history_and_nothing_else(made):
    s, body = made
    card = body["created"][0]
    patch(s, f"/api/cards/{card['id']}", {"expected_version": 1, "title": "Edited"})
    before = tables(s)
    r = delete(s, f"/api/cards/{card['id']}")
    assert r.status_code == 200 and r.json() == {"deleted": True, "revisions_deleted": 2}
    assert get(s, f"/api/cards/{card['id']}").status_code == 404
    assert count(s, "card_revisions", f"card_id = '{card['id']}'") == 0
    assert count(s, "cards") == len(body["created"]) - 1
    assert tables(s) == before
    assert delete(s, f"/api/cards/{card['id']}").status_code == 404


def test_a_deleted_concept_can_be_made_again(made):
    s, body = made
    delete(s, f"/api/cards/{body['created'][0]['id']}")
    again = generate(s)
    assert again.status_code in (200, 201)
    assert count(s, "cards") >= len(body["created"])


def test_erasing_the_identity_erases_the_cards(made):
    s, body = made
    assert post(s, "/api/identity/erase", {"confirm": True}).json()["cards_deleted"] == len(
        body["created"]
    )
    assert count(s, "cards") == 0 and count(s, "card_revisions") == 0


def test_the_database_refuses_to_alter_a_stored_revision_through_the_api_role(made):
    s, body = made
    cid = body["created"][0]["id"]
    with pytest.raises(Exception):  # noqa: B017  (any database error is the point)
        s.admin.execute("update public.card_revisions set content_hash = %s where card_id = %s",
                        ["c" * 64, cid])  # fmt: skip
