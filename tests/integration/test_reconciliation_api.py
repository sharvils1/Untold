"""Reconciliation API on real PostgreSQL (Supabase shim) with locally signed JWTs.
Every source here is TEST-AUTHORED, not real assistant output. NOT real Supabase."""

import logging
import uuid

import pytest
from apiutil import Stack, add_user, bearer, build_app, db_settings, token_for
from extractionutil import as_text, attribute, document, evidence
from fastapi.testclient import TestClient

from app.db.pool import Database

A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


@pytest.fixture
def stack(pg_server, db):
    add_user(db, A, None)
    add_user(db, B, None)
    database = Database(db_settings(pg_server.app_url(db.info.dbname)))
    database.pool.wait(timeout=10)
    app = build_app(database)
    try:
        yield Stack(app, TestClient(app, raise_server_exceptions=False), database, db)
    finally:
        database.close()


def attr(attr_id, label, value, provider, kind="observation", confidence=0.7, category="interest"):
    return attribute(
        attr_id, provider, label=label, value=value, category=category, confidence=confidence,
        evidence=[evidence(provider, kind, f"Evidence for {label} from {provider}.")],
    )  # fmt: skip


def bring(s, provider, attrs, uid=A, chunk=None, total=None):
    """Issue a prompt for the user and import one reply. Returns the extraction id."""
    eid = uuid.uuid4()
    s.admin.execute(
        "insert into public.extraction_requests (id, user_id, provider, prompt_version)"
        " values (%s, %s, %s, '1')",
        [eid, uid, provider],
    )
    r = s.client.post(
        "/api/extraction/imports",
        json={"provider": provider, "text": as_text(document(eid, provider, attrs, chunk=chunk))},
        headers=bearer(token_for(uid)),
    )
    assert r.status_code == 201, r.text
    return eid


def h(uid=A):
    return bearer(token_for(uid))


def run(s, uid=A):
    return s.client.post("/api/reconciliation/runs", headers=h(uid))


def latest(s, uid=A):
    r = s.client.get("/api/reconciliation/latest", headers=h(uid))
    assert r.status_code == 200, r.text
    return r.json()


def by_key(view):
    return {g["group_key"]: g for g in view["groups"]}


def decide(s, group, run_id, action, uid=A, expected=None, **extra):
    body = {"run_id": run_id, "action": action, "expected_decision_id": expected, **extra}
    return s.client.post(
        f"/api/reconciliation/groups/{group['id']}/decisions", json=body, headers=h(uid)
    )


@pytest.fixture
def two_sources(stack):
    """Claude and ChatGPT: one agreement, one contradiction, one variation, one each unique."""
    bring(stack, "claude", [
        attr("interest-folklore", "Folklore", "Likes reading folk tales.", "claude", "quote", 0.8),
        attr("personality-trait-crowds", "Crowds", "Enjoys large crowds.", "claude",
             category="personality_trait"),
        attr("interest-chess", "Chess", "Plays chess most evenings.", "claude"),
        attr("interest-maps", "Maps", "Collects old maps.", "claude", "inference", 0.4),
    ])  # fmt: skip
    bring(stack, "chatgpt", [
        attr("interest-folklore", "Folk tales", "Likes folk tales.", "chatgpt", "observation", 0.6),
        attr("personality-trait-crowds", "Crowds", "Does not enjoy large crowds.", "chatgpt",
             category="personality_trait"),
        attr("interest-chess", "Chess", "Studies endgame theory and annotated games.", "chatgpt"),
        attr("goal-novel", "Write a novel", "Wants to finish a novel.", "chatgpt", category="goal"),
    ])  # fmt: skip
    assert run(stack).status_code == 201
    return stack, latest(stack)


# ---- nothing to reconcile --------------------------------------------------------------------
def test_nothing_to_reconcile_is_honest_not_fabricated(stack):
    r = run(stack)
    assert r.status_code == 422 and r.json()["code"] == "nothing_to_reconcile"
    v = latest(stack)
    assert v["run"] is None and v["groups"] == [] and v["eligible_observations"] == 0
    assert stack.admin.execute("select count(*) from public.reconciliation_runs").fetchone()[0] == 0


def test_authentication_is_required(stack):
    assert stack.client.post("/api/reconciliation/runs").status_code == 401
    assert stack.client.get("/api/reconciliation/latest").status_code == 401


# ---- classification ---------------------------------------------------------------------------
def test_agreement_contradiction_variation_and_unique_are_told_apart(two_sources):
    _, v = two_sources
    g = by_key(v)
    assert g["interest/folklore"]["kind"] == "agreement"
    assert g["personality_trait/crowds"]["kind"] == "contradiction"
    assert g["interest/chess"]["kind"] == "variation"
    assert g["interest/maps"]["kind"] == "unique" and g["goal/novel"]["kind"] == "unique"
    assert [x["kind"] for x in v["groups"]] == sorted(
        (x["kind"] for x in v["groups"]),
        key=["contradiction", "variation", "agreement", "unique"].index,
    )
    assert v["single_source"] is False and v["run"]["version"] == 1 and v["stale"] is False


def test_agreement_has_a_verbatim_proposal_and_all_evidence_but_the_others_choose_nothing(
    two_sources,
):
    _, v = two_sources
    g = by_key(v)
    agree = g["interest/folklore"]
    assert agree["proposed"]["value"] == "Likes reading folk tales."  # highest confidence, verbatim
    assert {c["provider"] for c in agree["claims"]} == {"claude", "chatgpt"}
    assert all(c["evidence"] and c["evidence"][0]["text"] for c in agree["claims"])
    assert agree["confidence"] == 0.8  # mean 0.7 + 0.1 for a second provider
    for key in ("personality_trait/crowds", "interest/chess"):
        assert g[key]["proposed"] is None and g[key]["confidence"] is None
        assert len(g[key]["claims"]) == 2


def test_missing_observations_are_reported_as_not_mentioned_never_as_disagreement(two_sources):
    _, v = two_sources
    maps = by_key(v)["interest/maps"]
    assert [m["provider"] for m in maps["not_mentioned_by"]] == ["chatgpt"]
    assert maps["kind"] == "unique" and "not a disagreement" in maps["reason"]
    assert by_key(v)["interest/folklore"]["not_mentioned_by"] == []


def test_explicit_and_inferred_are_preserved_and_ambiguity_is_named(two_sources):
    _, v = two_sources
    maps = by_key(v)["interest/maps"]
    assert maps["basis"] == "inferred"
    assert set(maps["ambiguity"]) == {"inferred_only", "low_confidence"}
    assert maps["claims"][0]["basis"] == "inferred"
    assert by_key(v)["interest/folklore"]["basis"] == "explicit"


def test_one_source_only_says_a_second_perspective_is_needed(stack):
    bring(
        stack,
        "claude",
        [attr("interest-a", "A", "v", "claude"), attr("interest-b", "B", "w", "claude")],
    )
    assert run(stack).status_code == 201
    v = latest(stack)
    assert v["single_source"] is True
    assert {g["kind"] for g in v["groups"]} == {"unique"}
    assert all("second perspective" in g["reason"] for g in v["groups"])


def test_incomplete_extraction_is_flagged_and_not_blamed_for_silence(stack):
    bring(stack, "claude", [attr("interest-a", "A", "v", "claude")], chunk=(1, 2))
    bring(
        stack,
        "chatgpt",
        [attr("interest-a", "A", "v", "chatgpt"), attr("interest-b", "B", "w", "chatgpt")],
    )
    run(stack)
    g = by_key(latest(stack))
    assert "incomplete_source" in g["interest/a"]["ambiguity"]
    assert g["interest/b"]["not_mentioned_by"] == []  # claude's reply is incomplete


# ---- runs and versions ------------------------------------------------------------------------
def test_unchanged_inputs_reuse_the_run_and_changes_make_a_new_version(two_sources):
    s, v = two_sources
    again = run(s)
    assert again.status_code == 200 and again.json()["status"] == "unchanged"
    assert again.json()["run"]["id"] == v["run"]["id"]
    bring(s, "gemini", [attr("interest-folklore", "Folklore", "Likes folk tales.", "gemini")])
    assert latest(s)["stale"] is True  # new inputs, old run
    created = run(s)
    assert created.status_code == 201 and created.json()["run"]["version"] == 2
    assert latest(s)["stale"] is False
    assert s.admin.execute("select count(*) from public.reconciliation_runs").fetchone()[0] == 2


def test_rerunning_gives_equivalent_groups(two_sources):
    s, v = two_sources
    s.admin.execute(
        "update public.discoveries set status = 'confirmed' where attr_id = 'interest-chess'"
    )
    # A status change is not an input change: same run, same groups.
    assert run(s).json()["status"] == "unchanged"
    again = latest(s)
    strip = lambda view: [  # noqa: E731
        (g["group_key"], g["kind"], g["confidence"], sorted(c["discovery_id"] for c in g["claims"]))
        for g in view["groups"]
    ]
    assert strip(again) == strip(v)


def test_reconciliation_never_changes_discoveries(two_sources):
    s, v = two_sources
    snap = "select id, label, value, original_label, original_value, status, visibility, evidence::text from public.discoveries order by id"
    before = s.admin.execute(snap).fetchall()
    g = by_key(v)["interest/folklore"]
    assert decide(s, g, v["run"]["id"], "accept").status_code == 200
    run(s)
    assert s.admin.execute(snap).fetchall() == before
    assert (
        s.admin.execute(
            "select count(*) from public.discoveries where status='confirmed'"
        ).fetchone()[0]
        == 0
    )


# ---- rejected, edited, deleted ----------------------------------------------------------------
def test_rejected_discoveries_are_excluded_and_make_the_run_stale(two_sources):
    s, v = two_sources
    claim = next(
        c for c in by_key(v)["personality_trait/crowds"]["claims"] if c["provider"] == "chatgpt"
    )
    r = s.client.patch(
        f"/api/review/discoveries/{claim['discovery_id']}", json={"action": "reject"}, headers=h()
    )
    assert r.status_code == 200
    stale = latest(s)
    assert stale["stale"] is True and stale["groups"] == []
    g = by_key(v)["personality_trait/crowds"]
    assert decide(s, g, v["run"]["id"], "defer").status_code == 409
    assert run(s).status_code == 201
    fresh = by_key(latest(s))
    assert claim["discovery_id"] not in {
        c["discovery_id"] for x in fresh.values() for c in x["claims"]
    }
    assert (
        fresh["personality_trait/crowds"]["kind"] == "unique"
    )  # no contradiction from a rejection


def test_restoring_a_rejected_discovery_is_an_explicit_act_that_brings_it_back(two_sources):
    s, v = two_sources
    did = by_key(v)["interest/maps"]["claims"][0]["discovery_id"]

    def patch(a):
        return s.client.patch(f"/api/review/discoveries/{did}", json={"action": a}, headers=h())

    patch("reject")
    run(s)
    assert "interest/maps" not in by_key(latest(s))
    patch("confirm")
    run(s)
    assert "interest/maps" in by_key(latest(s))


def test_editing_a_discovery_changes_the_inputs(two_sources):
    s, v = two_sources
    claim = by_key(v)["interest/folklore"]["claims"][0]
    r = s.client.patch(
        f"/api/review/discoveries/{claim['discovery_id']}",
        json={"action": "edit", "label": "Folklore", "value": "Studies folklore professionally."},
        headers=h(),
    )
    assert r.status_code == 200 and latest(s)["stale"] is True


def test_deleted_import_leaves_no_trace_and_cannot_reappear(two_sources):
    s, v = two_sources
    g = by_key(v)["interest/folklore"]
    assert decide(s, g, v["run"]["id"], "accept").status_code == 200
    doomed = next(c for c in g["claims"] if c["provider"] == "chatgpt")
    ids = [
        c["discovery_id"]
        for x in v["groups"]
        for c in x["claims"]
        if c["extraction_id"] == doomed["extraction_id"]
    ]
    assert (
        s.client.delete(
            f"/api/extraction/imports/{doomed['extraction_id']}", headers=h()
        ).status_code
        == 200
    )
    left = s.admin.execute(
        "select count(*) from public.reconciliation_members where discovery_id = any(%s::uuid[])",
        [ids],
    ).fetchone()[0]
    assert left == 0
    assert (
        s.admin.execute("select count(*) from public.reconciliation_decisions").fetchone()[0] == 0
    )
    assert latest(s)["stale"] is True
    assert run(s).status_code == 201
    fresh = latest(s)
    seen = {c["discovery_id"] for x in fresh["groups"] for c in x["claims"]}
    assert not seen & set(ids)
    assert {x["kind"] for x in fresh["groups"]} == {"unique"}
    assert fresh["single_source"] is True
    assert by_key(fresh)["interest/folklore"]["decision"] is None


# ---- decisions --------------------------------------------------------------------------------
def test_accepting_a_proposal_is_recorded_and_not_a_confirmed_identity(two_sources):
    s, v = two_sources
    g = by_key(v)["interest/folklore"]
    r = decide(s, g, v["run"]["id"], "accept")
    assert r.status_code == 200
    d = r.json()["decision"]
    assert d["action"] == "accept" and d["chosen_discovery_ids"] == [g["proposed"]["discovery_id"]]
    assert by_key(latest(s))["interest/folklore"]["decision"]["id"] == d["id"]
    tables = {
        r[0] for r in s.admin.execute("select tablename from pg_tables where schemaname='public'")
    }
    assert not {"identity_attributes", "identities"} & tables  # nothing promoted to identity


def test_contradictions_need_the_users_choice_and_never_default(two_sources):
    s, v = two_sources
    g = by_key(v)["personality_trait/crowds"]
    rid = v["run"]["id"]
    r = decide(s, g, rid, "accept")
    assert r.status_code == 422 and r.json()["code"] == "choice_required"
    pick = g["claims"][0]["discovery_id"]
    r = decide(s, g, rid, "accept", chosen_discovery_ids=[pick])
    assert r.status_code == 200 and r.json()["decision"]["chosen_discovery_ids"] == [pick]


def test_keep_multiple_for_variations_and_contradictions_only(two_sources):
    s, v = two_sources
    rid = v["run"]["id"]
    var = by_key(v)["interest/chess"]
    both = [c["discovery_id"] for c in var["claims"]]
    assert decide(s, var, rid, "keep_multiple", chosen_discovery_ids=both[:1]).status_code == 422
    r = decide(s, var, rid, "keep_multiple", chosen_discovery_ids=both)
    assert r.status_code == 200 and sorted(r.json()["decision"]["chosen_discovery_ids"]) == sorted(
        both
    )
    agree = by_key(v)["interest/folklore"]
    ids = [c["discovery_id"] for c in agree["claims"]]
    assert decide(s, agree, rid, "keep_multiple", chosen_discovery_ids=ids).status_code == 422


def test_edit_reject_defer_and_validation(two_sources):
    s, v = two_sources
    rid = v["run"]["id"]
    g = by_key(v)["interest/folklore"]
    r = decide(s, g, rid, "edit", label="Folk tales", value="Loves old folk tales.")
    assert r.status_code == 200
    assert (r.json()["decision"]["label"], r.json()["decision"]["value"]) == (
        "Folk tales",
        "Loves old folk tales.",
    )
    assert (
        by_key(latest(s))["interest/folklore"]["proposed"]["value"] == "Likes reading folk tales."
    )  # source untouched
    cur = r.json()["decision"]["id"]
    for body, code in [
        ({"action": "edit", "label": " ", "value": "x"}, 422),
        ({"action": "edit", "label": "L", "value": "two\nlines"}, 422),
        ({"action": "edit", "label": "L", "value": "key sk-abcdefghijklmnopqrstuvwxyz1234"}, 422),
        (
            {
                "action": "edit",
                "label": "L",
                "value": "v",
                "chosen_discovery_ids": [g["claims"][0]["discovery_id"]],
            },
            422,
        ),
        ({"action": "reject", "label": "L"}, 422),
        ({"action": "defer", "chosen_discovery_ids": [g["claims"][0]["discovery_id"]]}, 422),
        ({"action": "accept", "chosen_discovery_ids": [str(uuid.uuid4())]}, 422),
        ({"action": "bogus"}, 422),
    ]:
        r = s.client.post(
            f"/api/reconciliation/groups/{g['id']}/decisions",
            json={"run_id": rid, "expected_decision_id": cur, **body}, headers=h(),
        )  # fmt: skip
        assert r.status_code == code, (body, r.text)
    assert decide(s, g, rid, "reject", expected=cur).status_code == 200
    r = decide(
        s, g, rid, "defer", expected=by_key(latest(s))["interest/folklore"]["decision"]["id"]
    )
    assert r.json()["decision"]["action"] == "defer"
    assert latest(s)["summary"]["deferred"] == 1


def test_decisions_are_append_only_history_and_the_newest_applies(two_sources):
    s, v = two_sources
    rid = v["run"]["id"]
    g = by_key(v)["interest/folklore"]
    first = decide(s, g, rid, "accept").json()["decision"]["id"]
    second = decide(s, g, rid, "reject", expected=first).json()["decision"]["id"]
    assert second > first
    assert (
        s.admin.execute("select count(*) from public.reconciliation_decisions").fetchone()[0] == 2
    )
    assert by_key(latest(s))["interest/folklore"]["decision"]["action"] == "reject"


def test_a_stale_client_cannot_overwrite_a_newer_decision(two_sources):
    s, v = two_sources
    rid = v["run"]["id"]
    g = by_key(v)["interest/folklore"]
    assert decide(s, g, rid, "accept").status_code == 200
    r = decide(s, g, rid, "reject", expected=None)  # still believes it is undecided
    assert r.status_code == 409 and r.json()["code"] == "decision_changed"
    assert (
        s.admin.execute("select count(*) from public.reconciliation_decisions").fetchone()[0] == 1
    )
    r = decide(s, g, rid, "reject", expected=999999)
    assert r.status_code == 409


def test_an_old_run_cannot_take_decisions(two_sources):
    s, v = two_sources
    old = v["run"]["id"]
    bring(s, "gemini", [attr("interest-folklore", "Folklore", "Likes folk tales.", "gemini")])
    run(s)
    g = by_key(latest(s))["interest/folklore"]
    r = decide(s, g, old, "defer")
    assert r.status_code == 409 and r.json()["code"] == "stale_run"
    assert (
        s.admin.execute("select count(*) from public.reconciliation_decisions").fetchone()[0] == 0
    )


def test_decisions_carry_forward_only_for_unchanged_groups(two_sources):
    s, v = two_sources
    rid = v["run"]["id"]
    folk, maps = by_key(v)["interest/folklore"], by_key(v)["interest/maps"]
    decide(s, folk, rid, "accept")
    decide(s, maps, rid, "defer")
    bring(s, "gemini", [attr("interest-folklore", "Folklore", "Likes folk tales.", "gemini")])
    assert run(s).status_code == 201
    g = by_key(latest(s))
    assert g["interest/maps"]["decision"]["action"] == "defer"  # unchanged group keeps its decision
    assert (
        g["interest/folklore"]["decision"] is None
    )  # content changed: earlier decision is outdated
    assert g["interest/folklore"]["previous_decision_outdated"] is True


# ---- isolation --------------------------------------------------------------------------------
def test_users_never_see_or_decide_for_each_other(two_sources):
    s, v = two_sources
    assert latest(s, B)["run"] is None and latest(s, B)["groups"] == []
    assert run(s, B).status_code == 422
    g = by_key(v)["interest/folklore"]
    r = decide(s, g, v["run"]["id"], "defer", uid=B)
    assert r.status_code == 409 and r.json()["code"] == "stale_run"  # B has no such run
    bring(
        s, "claude", [attr("interest-folklore", "Folklore", "Plays folk guitar.", "claude")], uid=B
    )
    assert run(s, B).status_code == 201
    vb = latest(s, B)
    r = decide(s, g, vb["run"]["id"], "defer", uid=B)  # A's group id under B's run
    assert r.status_code == 404
    assert [c["value"] for x in vb["groups"] for c in x["claims"]] == ["Plays folk guitar."]
    assert decide(s, g, v["run"]["id"], "defer").status_code == 200  # A is unaffected
    assert latest(s)["run"]["id"] == v["run"]["id"]


def test_same_attribute_ids_across_users_do_not_merge(stack):
    for uid in (A, B):
        bring(
            stack,
            "claude",
            [attr("interest-folklore", "Folklore", "Likes folk tales.", "claude")],
            uid=uid,
        )
        bring(
            stack,
            "chatgpt",
            [attr("interest-folklore", "Folklore", "Likes folk tales.", "chatgpt")],
            uid=uid,
        )
        run(stack, uid)
    va, vb = latest(stack, A), latest(stack, B)
    ids_a = {c["discovery_id"] for g in va["groups"] for c in g["claims"]}
    ids_b = {c["discovery_id"] for g in vb["groups"] for c in g["claims"]}
    assert len(ids_a) == len(ids_b) == 2 and not ids_a & ids_b


def test_no_content_is_logged_by_reconciliation(two_sources, caplog):
    s, v = two_sources
    caplog.set_level(logging.DEBUG)
    caplog.clear()
    run(s)
    decide(
        s,
        by_key(v)["interest/folklore"],
        v["run"]["id"],
        "edit",
        label="Secretive label",
        value="Secretive value text",
    )
    latest(s)
    assert "Secretive" not in caplog.text and "folk tales" not in caplog.text
