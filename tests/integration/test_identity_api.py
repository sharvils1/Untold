"""Canonical identity API on real PostgreSQL (Supabase shim) with locally signed JWTs.
Every source here is TEST-AUTHORED, not real assistant output. NOT real Supabase."""

import hashlib
import json
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from test_reconciliation_api import (  # noqa: F401  (fixtures are used by name)
    A,
    B,
    attr,
    bring,
    by_key,
    decide,
    h,
    latest,
    run,
    stack,
    two_sources,
)

SECRET_LOOKING = "sk-" + "a1b2c3d4e5f6g7h8i9j0k1l2m3"


def get(s, path, uid=A):
    return s.client.get(path, headers=h(uid))


def post(s, path, body, uid=A):
    return s.client.post(path, json=body, headers=h(uid))


def patch(s, path, body, uid=A):
    return s.client.patch(path, json=body, headers=h(uid))


def identity(s, uid=A):
    r = get(s, "/api/identity", uid)
    assert r.status_code == 200, r.text
    return r.json()


def promote(s, group, view, uid=A, confirm=True, decision_id=None):
    return post(
        s,
        "/api/identity/promotions",
        {
            "group_id": group["id"],
            "run_id": view["run"]["id"],
            "decision_id": decision_id if decision_id is not None else group["decision"]["id"],
            "confirm": confirm,
        },
        uid,
    )


def decide_group(s, key, action, uid=A, **extra):
    view = latest(s, uid)
    g = by_key(view)[key]
    expected = g["decision"]["id"] if g["decision"] else None
    r = decide(s, g, view["run"]["id"], action, uid=uid, expected=expected, **extra)
    assert r.status_code == 200, r.text
    view = latest(s, uid)
    return view, by_key(view)[key]


def accept_and_promote(s, key, chosen=None, uid=A):
    extra = {"chosen_discovery_ids": [chosen]} if chosen else {}
    view, g = decide_group(s, key, "accept", uid, **extra)
    return promote(s, g, view, uid)


def count(s, table, where="true"):
    return s.admin.execute(f"select count(*) from public.{table} where {where}").fetchone()[0]


def author(s, label="Night walks", value="Walks at night to think.", uid=A, category="custom"):
    return post(s, "/api/identity/attributes",
                {"category": category, "label": label, "value": value}, uid)  # fmt: skip


def claim_of(g, provider):
    return next(c for c in g["claims"] if c["provider"] == provider)


# ---- nothing is automatic -------------------------------------------------------------------
def test_importing_reconciling_and_deciding_never_creates_identity(two_sources):
    s, view = two_sources
    for key in by_key(view):
        decide_group(s, key, "defer")
    decide_group(s, "interest/folklore", "accept")
    decide_group(s, "interest/maps", "accept")
    assert identity(s) == {"revision": 0, "attributes": [], "removed": [], "latest_snapshot": None}
    for table in ("attributes", "attribute_sources", "revisions", "profiles", "snapshots"):
        assert count(s, f"identity_{table}") == 0, table


def test_authentication_is_required(stack):
    for method, path in (
        ("get", "/api/identity"), ("post", "/api/identity/promotions"),
        ("post", "/api/identity/attributes"), ("get", "/api/identity/public-preview"),
        ("get", "/api/identity/snapshots"), ("post", "/api/identity/erase"),
    ):  # fmt: skip
        assert getattr(stack.client, method)(path).status_code == 401, path


# ---- promotion eligibility ------------------------------------------------------------------
def test_accepting_an_agreement_promotes_it_private_and_confirmed(two_sources):
    s, view = two_sources
    r = accept_and_promote(s, "interest/folklore")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["revision"] == 1 and len(body["attributes"]) == 1
    a = body["attributes"][0]
    assert (a["origin"], a["status"], a["visibility"], a["version"]) == (
        "promoted", "confirmed", "private", 1,
    )  # fmt: skip
    assert a["basis"] in ("explicit", "mixed", "inferred") and 0 < a["confidence"] <= 1
    assert a["support"] == "supported" and a["source_count"] == 2  # chosen + supporting
    g = by_key(view)["interest/folklore"]
    assert a["label"] == g["proposed"]["label"] and a["value"] == g["proposed"]["value"]
    assert identity(s)["revision"] == 1


def test_promotion_needs_a_current_decision_and_explicit_confirmation(two_sources):
    s, view = two_sources
    g = by_key(view)["interest/folklore"]
    r = promote(s, g, view, decision_id=1)  # nothing decided yet
    assert r.status_code == 409 and r.json()["code"] == "decision_changed"
    view, g = decide_group(s, "interest/folklore", "accept")
    r = promote(s, g, view, confirm=False)
    assert r.status_code == 422 and r.json()["code"] == "confirmation_required"
    r = promote(s, g, view, decision_id=g["decision"]["id"] + 99)
    assert r.status_code == 409 and r.json()["code"] == "decision_changed"
    assert count(s, "identity_attributes") == 0 and count(s, "identity_revisions") == 0


@pytest.mark.parametrize("action", ["reject", "defer"])
def test_reject_and_defer_decisions_are_not_promotable(two_sources, action):
    s, _ = two_sources
    view, g = decide_group(s, "interest/chess", action)
    r = promote(s, g, view)
    assert r.status_code == 422 and r.json()["code"] == "not_promotable"
    assert count(s, "identity_attributes") == 0


def test_a_contradiction_is_promoted_only_as_the_user_resolved_it(two_sources):
    s, view = two_sources
    g = by_key(view)["personality_trait/crowds"]
    chosen = claim_of(g, "claude")
    r = accept_and_promote(s, "personality_trait/crowds", chosen["discovery_id"])
    assert r.status_code == 201
    a = r.json()["attributes"][0]
    assert a["value"] == "Enjoys large crowds." and a["source_count"] == 1
    d = get(s, f"/api/identity/attributes/{a['id']}").json()
    assert [x["provider"] for x in d["sources"]] == ["claude"]  # the dissent is not linked


def test_keep_multiple_promotes_each_chosen_claim_separately(two_sources):
    s, view = two_sources
    g = by_key(view)["interest/chess"]
    ids = [c["discovery_id"] for c in g["claims"]]
    view, g = decide_group(s, "interest/chess", "keep_multiple", chosen_discovery_ids=ids)
    r = promote(s, g, view)
    assert r.status_code == 201 and len(r.json()["attributes"]) == 2
    assert len({a["key"] for a in r.json()["attributes"]}) == 2
    assert identity(s)["revision"] == 1  # one action, one revision
    assert count(s, "identity_attribute_history") == 2


def test_an_edit_decision_promotes_the_users_own_wording(two_sources):
    s, view = two_sources
    view, g = decide_group(s, "personality_trait/crowds", "edit", label="Crowds",
                           value="Likes small gatherings, tires in large crowds.")  # fmt: skip
    r = promote(s, g, view)
    assert r.status_code == 201
    a = r.json()["attributes"][0]
    assert (
        a["value"] == "Likes small gatherings, tires in large crowds."
        and a["status"] == "confirmed"
    )
    assert a["source_count"] == 2 and a["confidence"] == min(c["confidence"] for c in g["claims"])


def test_a_decision_cannot_be_promoted_twice_or_over_an_active_attribute(two_sources):
    s, view = two_sources
    assert accept_and_promote(s, "interest/maps").status_code == 201
    view = latest(s)
    g = by_key(view)["interest/maps"]
    r = promote(s, g, view)
    assert r.status_code == 409 and r.json()["code"] == "already_promoted"
    view, g = decide_group(s, "interest/maps", "edit", label="Maps", value="Draws imaginary maps.")
    r = promote(s, g, view)
    assert r.status_code == 409 and r.json()["code"] == "already_in_identity"
    assert len(identity(s)["attributes"]) == 1 and identity(s)["revision"] == 1


def test_promotion_is_refused_when_the_comparison_is_stale(two_sources):
    s, view = two_sources
    view, g = decide_group(s, "interest/maps", "accept")
    bring(s, "gemini", [attr("interest-sailing", "Sailing", "Sails.", "gemini")])
    r = promote(s, g, view)
    assert r.status_code == 409 and r.json()["code"] == "stale_run"
    assert count(s, "identity_attributes") == 0


# ---- rejected and deleted sources -----------------------------------------------------------
def reject_discovery(s, discovery_id, uid=A):
    r = s.client.patch(f"/api/review/discoveries/{discovery_id}", json={"action": "reject"},
                       headers=h(uid))  # fmt: skip
    assert r.status_code == 200, r.text


def test_a_source_rejected_before_promotion_cannot_be_promoted(two_sources):
    s, view = two_sources
    view, g = decide_group(s, "interest/maps", "accept")
    reject_discovery(s, g["claims"][0]["discovery_id"])
    r = promote(s, g, view)
    assert r.status_code == 409 and r.json()["code"] == "stale_run"
    # After a fresh comparison the rejected discovery is not in any group at all.
    assert run(s).status_code == 201
    assert "interest/maps" not in by_key(latest(s))
    assert count(s, "identity_attributes") == 0


def test_rejecting_a_source_later_keeps_the_statement_but_withdraws_support(two_sources):
    s, view = two_sources
    r = accept_and_promote(s, "interest/maps")
    a = r.json()["attributes"][0]
    assert patch(s, f"/api/identity/attributes/{a['id']}",
                 {"expected_version": 1, "visibility": "public", "confirm_public": True}).status_code == 200  # fmt: skip
    assert [x["label"] for x in get(s, "/api/identity/public-preview").json()["attributes"]] == [
        "Maps"
    ]
    g = by_key(view)["interest/maps"]
    reject_discovery(s, g["claims"][0]["discovery_id"])
    cur = identity(s)["attributes"][0]
    assert cur["support"] == "source_rejected" and cur["label"] == "Maps"
    assert get(s, "/api/identity/public-preview").json()["attributes"] == []
    # It cannot be made public again while the source stays rejected.
    pr = patch(s, f"/api/identity/attributes/{a['id']}",
               {"expected_version": 2, "visibility": "private"})  # fmt: skip
    assert pr.status_code == 200
    r = patch(s, f"/api/identity/attributes/{a['id']}",
              {"expected_version": 3, "visibility": "public", "confirm_public": True})  # fmt: skip
    assert r.status_code == 422 and r.json()["code"] == "source_unavailable"
    # Confirming the discovery again in review is an explicit act and restores support.
    s.client.patch(f"/api/review/discoveries/{g['claims'][0]['discovery_id']}",
                   json={"action": "confirm"}, headers=h())  # fmt: skip
    assert identity(s)["attributes"][0]["support"] == "supported"


def test_deleting_the_import_removes_evidence_and_keeps_only_the_statement(stack):
    eid = bring(stack, "claude", [attr("interest-maps", "Maps", "Collects old maps.", "claude")])
    bring(stack, "chatgpt", [attr("interest-maps", "Maps", "Collects old maps.", "chatgpt")])
    assert run(stack).status_code == 201
    r = accept_and_promote(stack, "interest/maps")
    a = r.json()["attributes"][0]
    patch(stack, f"/api/identity/attributes/{a['id']}",
          {"expected_version": 1, "visibility": "public", "confirm_public": True})  # fmt: skip
    assert stack.client.delete(f"/api/extraction/imports/{eid}", headers=h()).status_code == 200
    d = get(stack, f"/api/identity/attributes/{a['id']}").json()
    states = sorted(x["state"] for x in d["sources"])
    assert states == ["available", "deleted"]
    deleted = next(x for x in d["sources"] if x["state"] == "deleted")
    assert deleted["evidence"] == [] and deleted["provider"] is None and deleted["label"] is None
    assert d["attribute"]["support"] == "supported"  # the other source remains
    # Delete the second import too: nothing supports the statement any more.
    stack.admin.execute("delete from public.extraction_requests")
    d = get(stack, f"/api/identity/attributes/{a['id']}").json()
    assert d["attribute"]["support"] == "source_deleted" and d["attribute"]["label"] == "Maps"
    assert all(x["state"] == "deleted" and x["evidence"] == [] for x in d["sources"])
    assert get(stack, "/api/identity/public-preview").json()["attributes"] == []
    assert count(stack, "discoveries") == 0 and count(stack, "reconciliation_groups") == 0
    # It cannot come back by promotion: the group and its decision are gone.
    assert run(stack).status_code == 422


# ---- evidence and provenance ----------------------------------------------------------------
def test_evidence_is_live_owner_only_and_never_in_lists(two_sources):
    s, view = two_sources
    r = accept_and_promote(s, "interest/folklore")
    a = r.json()["attributes"][0]
    assert "evidence" not in json.dumps(identity(s))
    d = get(s, f"/api/identity/attributes/{a['id']}").json()
    assert {x["provider"] for x in d["sources"]} == {"claude", "chatgpt"}
    assert all(x["evidence"] and x["state"] == "available" for x in d["sources"])
    chosen = next(x for x in d["sources"] if x["role"] == "chosen")
    stored = s.admin.execute(
        "select evidence from public.discoveries where id = %s",
        [by_key(view)["interest/folklore"]["proposed"]["discovery_id"]],
    ).fetchone()[0]
    assert [e["text"] for e in chosen["evidence"]] == [e["text"] for e in stored]
    assert get(s, f"/api/identity/attributes/{a['id']}", B).status_code == 404


def test_the_identity_stores_no_copy_of_evidence(two_sources):
    s, _ = two_sources
    accept_and_promote(s, "interest/folklore")
    dump = json.dumps(
        {
            t: s.admin.execute(f"select to_jsonb(t) from public.{t} t").fetchall()
            for t in (
                "identity_attributes",
                "identity_attribute_sources",
                "identity_attribute_history",
                "identity_revisions",
            )  # fmt: skip
        },
        default=str,
    )
    assert "Evidence for" not in dump and "claude" not in dump and "chatgpt" not in dump


# ---- ownership ------------------------------------------------------------------------------
def test_other_users_see_nothing_and_get_404(two_sources):
    s, view = two_sources
    r = accept_and_promote(s, "interest/folklore")
    a = r.json()["attributes"][0]
    own = author(s).json()
    assert identity(s, B) == {
        "revision": 0,
        "attributes": [],
        "removed": [],
        "latest_snapshot": None,
    }
    assert get(s, f"/api/identity/attributes/{a['id']}", B).status_code == 404
    for path in ("", "/remove", "/restore"):
        url = f"/api/identity/attributes/{a['id']}{path}"
        body = {"expected_version": 1} | ({"label": "Hijack"} if not path else {})
        call = patch if not path else post
        assert call(s, url, body, B).status_code == 404
    g = by_key(latest(s))["interest/folklore"]
    assert promote(s, g, latest(s), uid=B, decision_id=g["decision"]["id"]).status_code == 404
    assert get(s, "/api/identity/public-preview", B).json()["attributes"] == []
    assert get(s, "/api/identity/revisions", B).json() == []
    post(s, "/api/identity/snapshots", {"expected_revision": 2})
    snap = get(s, "/api/identity/snapshots").json()[0]
    assert get(s, f"/api/identity/snapshots/{snap['id']}", B).status_code == 404
    assert post(s, "/api/identity/erase", {"confirm": True}, B).json()["attributes_deleted"] == 0
    assert len(identity(s)["attributes"]) == 2 and own["id"]


# ---- authoring, editing, visibility ---------------------------------------------------------
def test_authored_attributes_are_private_and_user_stated(stack):
    r = author(stack)
    assert r.status_code == 201
    a = r.json()
    assert (a["origin"], a["basis"], a["confidence"], a["visibility"], a["support"]) == (
        "authored", "user_stated", None, "private", "authored",
    )  # fmt: skip
    assert identity(stack)["revision"] == 1


@pytest.mark.parametrize(
    ("label", "value", "code"),
    [
        ("Faith", "Prays every day.", "sensitive_category"),
        ("Key", f"My key is {SECRET_LOOKING}", "secret_detected"),
        ("", "Something", "invalid_request"),
        ("Line", "two\nlines", "invalid_request"),
        ("x" * 81, "Too long label", "invalid_request"),
    ],
)
def test_authored_text_is_validated(stack, label, value, code):
    r = author(stack, label, value)
    assert r.status_code == 422 and r.json()["code"] == code
    assert count(stack, "identity_attributes") == 0 and count(stack, "identity_revisions") == 0


def test_editing_records_history_and_keeps_the_original(stack):
    a = author(stack).json()
    r = patch(stack, f"/api/identity/attributes/{a['id']}",
              {"expected_version": 1, "value": "Walks at night to clear my head."})  # fmt: skip
    assert r.status_code == 200
    e = r.json()
    assert (e["status"], e["version"], e["original_value"]) == (
        "edited",
        2,
        "Walks at night to think.",
    )
    r = patch(
        stack,
        f"/api/identity/attributes/{a['id']}",
        {"expected_version": 2, "value": "Walks at night to think."},
    )  # back to the start
    assert r.json()["status"] == "confirmed"
    hist = get(stack, f"/api/identity/attributes/{a['id']}").json()["history"]
    assert [x["action"] for x in hist] == ["author", "edit", "edit"]
    assert hist[1]["before"]["value"] == "Walks at night to think."
    assert hist[1]["after"]["value"] == "Walks at night to clear my head."
    assert identity(stack)["revision"] == 3


def test_stale_and_no_op_writes_change_nothing(stack):
    a = author(stack).json()
    url = f"/api/identity/attributes/{a['id']}"
    assert patch(stack, url, {"expected_version": 1, "label": "Moon walks"}).status_code == 200
    r = patch(stack, url, {"expected_version": 1, "label": "Sun walks"})
    assert r.status_code == 409 and r.json()["code"] == "stale_attribute"
    r = patch(stack, url, {"expected_version": 2, "label": "Moon walks"})
    assert r.status_code == 422 and r.json()["code"] == "no_change"
    assert post(stack, url + "/remove", {"expected_version": 1}).status_code == 409
    assert (
        identity(stack)["revision"] == 2
        and identity(stack)["attributes"][0]["label"] == "Moon walks"
    )


def test_concurrent_writers_with_the_same_version_one_wins(stack):
    a = author(stack).json()
    url = f"/api/identity/attributes/{a['id']}"

    def write(n):
        return patch(stack, url, {"expected_version": 1, "label": f"Writer {n}"}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(write, (1, 2)))
    assert codes == [200, 409]
    assert identity(stack)["revision"] == 2 and count(stack, "identity_revisions") == 2
    assert identity(stack)["attributes"][0]["version"] == 2


def test_concurrent_promotions_of_one_decision_create_it_once(two_sources):
    s, _ = two_sources
    view, g = decide_group(s, "interest/maps", "accept")

    def go(_):
        return promote(s, g, view).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(go, (1, 2)))
    assert codes == [201, 409]
    assert count(s, "identity_attributes") == 1 and count(s, "identity_revisions") == 1


def test_public_requires_confirmation_and_only_eligible_fields_are_exposed(two_sources):
    s, _ = two_sources
    a = author(s).json()
    b = accept_and_promote(s, "interest/folklore").json()["attributes"][0]
    url = f"/api/identity/attributes/{a['id']}"
    r = patch(s, url, {"expected_version": 1, "visibility": "public"})
    assert r.status_code == 422 and r.json()["code"] == "confirmation_required"
    assert patch(s, url, {"expected_version": 1, "visibility": "connections"}).status_code == 422
    assert get(s, "/api/identity/public-preview").json()["attributes"] == []  # private by default
    assert patch(s, url, {"expected_version": 1, "visibility": "public", "confirm_public": True}).status_code == 200  # fmt: skip
    preview = get(s, "/api/identity/public-preview").json()["attributes"]
    assert [set(p) for p in preview] == [{"id", "category", "label", "value"}]
    assert preview[0]["label"] == "Night walks"  # the private promoted one is absent
    assert b["label"] not in json.dumps(preview)
    # Editing public wording returns it to private: the new text was never confirmed as public.
    r = patch(s, url, {"expected_version": 2, "value": "Walks very late."})
    assert r.json()["visibility"] == "private"
    assert get(s, "/api/identity/public-preview").json()["attributes"] == []
    r = patch(s, url, {"expected_version": 3, "value": "Walks early.", "visibility": "public",
                       "confirm_public": True})  # fmt: skip
    assert r.status_code == 200 and r.json()["visibility"] == "public"
    r = patch(s, url, {"expected_version": 4, "value": "Walks again.", "visibility": "public",
                       "confirm_public": True})  # fmt: skip
    assert r.status_code == 422


def test_remove_and_restore(two_sources):
    s, _ = two_sources
    a = author(s).json()
    url = f"/api/identity/attributes/{a['id']}"
    patch(s, url, {"expected_version": 1, "visibility": "public", "confirm_public": True})
    r = post(s, url + "/remove", {"expected_version": 2})
    assert (
        r.status_code == 200
        and r.json()["status"] == "removed"
        and r.json()["visibility"] == "private"
    )
    view = identity(s)
    assert view["attributes"] == [] and [x["id"] for x in view["removed"]] == [a["id"]]
    assert get(s, "/api/identity/public-preview").json()["attributes"] == []
    assert patch(s, url, {"expected_version": 3, "label": "Edit while removed"}).status_code == 422
    r = post(s, url + "/restore", {"expected_version": 3})
    assert r.status_code == 200 and (r.json()["status"], r.json()["visibility"]) == (
        "confirmed",
        "private",
    )
    assert post(s, url + "/restore", {"expected_version": 4}).json()["code"] == "not_removed"


def test_a_removed_promoted_attribute_cannot_be_restored_over_a_new_one(two_sources):
    s, _ = two_sources
    a = accept_and_promote(s, "interest/maps").json()["attributes"][0]
    url = f"/api/identity/attributes/{a['id']}"
    assert post(s, url + "/remove", {"expected_version": 1}).status_code == 200
    view, g = decide_group(s, "interest/maps", "edit", label="Maps", value="Draws maps.")
    assert promote(s, g, view).status_code == 201  # explicit re-promotion is allowed
    r = post(s, url + "/restore", {"expected_version": 2})
    assert r.status_code == 409 and r.json()["code"] == "already_in_identity"


# ---- snapshots ------------------------------------------------------------------------------
def test_snapshots_are_deterministic_stale_protected_and_free_of_evidence(two_sources):
    s, _ = two_sources
    r = post(s, "/api/identity/snapshots", {"expected_revision": 0})
    assert r.status_code == 422 and r.json()["code"] == "empty_identity"
    accept_and_promote(s, "interest/folklore")
    author(s)
    r = post(s, "/api/identity/snapshots", {"expected_revision": 1})
    assert r.status_code == 409 and r.json()["code"] == "stale_identity"
    r = post(s, "/api/identity/snapshots", {"expected_revision": 2})
    assert r.status_code == 201 and r.json()["status"] == "created"
    snap = r.json()["snapshot"]
    assert snap["version"] == 1 and snap["revision"] == 2 and snap["attribute_count"] == 2
    canonical = json.dumps(
        snap["content"], sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    assert hashlib.sha256(canonical.encode()).hexdigest() == snap["content_hash"]
    text = json.dumps(snap["content"])
    for forbidden in ("Evidence for", "claude", "chatgpt", str(A), "discovery", "decision"):
        assert forbidden not in text, forbidden
    assert set(snap["content"]["attributes"][0]) == {
        "id", "key", "category", "label", "value", "basis", "confidence", "visibility", "origin",
        "edited",
    }  # fmt: skip
    again = post(s, "/api/identity/snapshots", {"expected_revision": 2})
    assert again.status_code == 200 and again.json()["status"] == "unchanged"
    assert again.json()["snapshot"]["id"] == snap["id"] and count(s, "identity_snapshots") == 1


def test_a_snapshot_is_unchanged_by_later_edits_and_a_new_one_is_a_new_version(two_sources):
    s, _ = two_sources
    a = author(s).json()
    first = post(s, "/api/identity/snapshots", {"expected_revision": 1}).json()["snapshot"]
    patch(s, f"/api/identity/attributes/{a['id']}", {"expected_version": 1, "label": "Moon walks"})
    stored = get(s, f"/api/identity/snapshots/{first['id']}").json()
    assert stored == first and stored["content"]["attributes"][0]["label"] == "Night walks"
    second = post(s, "/api/identity/snapshots", {"expected_revision": 2}).json()
    assert second["status"] == "created" and second["snapshot"]["version"] == 2
    listing = get(s, "/api/identity/snapshots").json()
    assert [x["version"] for x in listing] == [2, 1] and "content" not in listing[0]
    assert identity(s)["latest_snapshot"]["version"] == 2


def test_removed_attributes_are_not_in_snapshots(stack):
    a = author(stack).json()
    author(stack, "Maps", "Likes maps.", category="interest")
    post(stack, f"/api/identity/attributes/{a['id']}/remove", {"expected_version": 1})
    snap = post(stack, "/api/identity/snapshots", {"expected_revision": 3}).json()["snapshot"]
    assert [x["label"] for x in snap["content"]["attributes"]] == ["Maps"]


# ---- history and erase ----------------------------------------------------------------------
def test_every_change_is_one_revision_with_before_and_after(stack):
    a = author(stack).json()
    url = f"/api/identity/attributes/{a['id']}"
    patch(stack, url, {"expected_version": 1, "visibility": "public", "confirm_public": True})
    post(stack, url + "/remove", {"expected_version": 2})
    revs = get(stack, "/api/identity/revisions").json()
    assert [(r["revision"], r["action"]) for r in revs] == [
        (3, "remove"),
        (2, "visibility"),
        (1, "author"),
    ]
    assert revs[1]["changes"][0]["before"]["visibility"] == "private"
    assert revs[1]["changes"][0]["after"]["visibility"] == "public"


def test_erase_needs_confirmation_and_removes_only_the_identity(two_sources):
    s, _ = two_sources
    accept_and_promote(s, "interest/folklore")
    post(s, "/api/identity/snapshots", {"expected_revision": 1})
    author(s, uid=B)
    assert post(s, "/api/identity/erase", {"confirm": False}).status_code == 422
    r = post(s, "/api/identity/erase", {"confirm": True})
    assert r.status_code == 200
    assert r.json() == {
        "cards_deleted": 0,
        "proposals_deleted": 0,
        "avatars_deleted": 0,
        "snapshots_deleted": 1,
        "revisions_deleted": 1,
        "attributes_deleted": 1,
    }
    assert identity(s) == {"revision": 0, "attributes": [], "removed": [], "latest_snapshot": None}
    assert len(identity(s, B)["attributes"]) == 1
    assert count(s, "discoveries") > 0  # imports are not identity
    assert count(s, "reconciliation_decisions") > 0


def test_identity_content_is_never_logged(stack, caplog):
    caplog.set_level(logging.DEBUG)
    r = author(stack, "Zebra lantern", "Collects unmistakable zebra lanterns.")
    assert r.status_code == 201
    patch(stack, f"/api/identity/attributes/{r.json()['id']}",
          {"expected_version": 1, "value": "Collects unmistakable zebra lamps."})  # fmt: skip
    author(stack, "Faith", "Prays every day.")  # rejected
    logged = " ".join(rec.getMessage() for rec in caplog.records)
    assert "zebra" not in logged.lower() and "prays" not in logged.lower()


def test_the_unknown_uuid_and_a_random_group_are_plain_404s(stack):
    assert get(stack, f"/api/identity/attributes/{uuid.uuid4()}").status_code == 404
    assert get(stack, f"/api/identity/snapshots/{uuid.uuid4()}").status_code == 404
    r = post(stack, "/api/identity/promotions",
             {"group_id": str(uuid.uuid4()), "run_id": str(uuid.uuid4()), "decision_id": 1,
              "confirm": True})  # fmt: skip
    assert r.status_code == 404
