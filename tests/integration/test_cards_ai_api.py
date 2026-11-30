"""AI card proposals on real PostgreSQL (Supabase shim) with a FAKE provider (spec 07).

Every identity statement here is TEST-AUTHORED and the provider is a FAKE: nothing in this file is a
real call to OpenAI. NOT real Supabase.
"""

import json
import logging

import pytest
from aiutil import SECRET, FakeProvider, FakeStore, grounded, install
from test_cards_api import IDENTITY_TABLES, delete, generate, made, rich, tables  # noqa: F401
from test_identity_api import A, B, count, get, identity, patch, post, stack, two_sources  # noqa: F401

from app.imagegen.provider import ProviderError


@pytest.fixture
def ai(rich):
    provider = FakeProvider()
    install(rich.app, provider, FakeStore())
    return rich, provider


def attrs(s, uid=A):
    return identity(s, uid)["attributes"]


def pick(s, *labels, uid=A):
    live = {a["label"]: a for a in attrs(s, uid)}
    return [live[label]["id"] for label in labels]


def preview(s, ids, uid=A):
    r = post(s, "/api/cards/ai/preview", {"attribute_ids": ids}, uid)
    assert r.status_code == 200, r.text
    return r.json()


def ask(s, ids, uid=A, **over):
    p = preview(s, ids, uid)
    body = {
        "attribute_ids": ids,
        "expected_identity_revision": p["identity_revision"],
        "payload_hash": p["payload_hash"],
    } | over
    return post(s, "/api/cards/ai/proposals", body, uid)


def made_proposals(s, labels=("Folklore", "Maps"), uid=A):
    r = ask(s, pick(s, *labels, uid=uid), uid)
    assert r.status_code == 201, r.text
    return r.json()


LABELS = ("Folklore", "Maps", "Write a novel")


# ---- availability and fallback -------------------------------------------------------------


def test_authentication_is_required(stack):
    for method, path in (
        ("get", "/api/ai/status"), ("post", "/api/cards/ai/preview"),
        ("post", "/api/cards/ai/proposals"), ("get", "/api/cards/ai/proposals"),
        ("post", "/api/cards/ai/proposals/00000000-0000-4000-8000-000000000000/accept"),
        ("post", "/api/cards/ai/proposals/00000000-0000-4000-8000-000000000000/reject"),
    ):  # fmt: skip
        assert getattr(stack.client, method)(path).status_code == 401, path


def test_without_a_provider_everything_else_still_works(rich):
    install(rich.app, None, None)  # nothing configured
    status = get(rich, "/api/ai/status").json()
    assert status["text"] == {"available": False, "reason": "not_configured",
                              "quota": status["text"]["quota"]}  # fmt: skip
    assert status["image"]["available"] is False
    ids = pick(rich, *LABELS)
    p = preview(rich, ids)
    assert p["available"] is False and p["model"] is None
    r = ask(rich, ids)
    assert r.status_code == 503 and r.json()["code"] == "not_configured"
    assert generate(rich).status_code == 201  # deterministic engine unaffected
    assert get(rich, "/api/cards").status_code == 200


def test_status_reports_features_and_never_the_key(ai):
    s, _ = ai
    r = get(s, "/api/ai/status")
    body = r.json()
    assert body["text"]["available"] is True and body["image"]["available"] is True
    assert body["text"]["quota"]["minute"] == {"limit": 3, "used": 0, "left": 3}
    assert SECRET not in r.text and "fake-text" not in r.text


# ---- preview and consent -------------------------------------------------------------------


def test_preview_shows_exactly_what_would_be_sent_and_calls_nothing(ai):
    s, provider = ai
    ids = pick(s, *LABELS)
    p = preview(s, ids)
    assert provider.text_calls == []
    assert [c["alias"] for c in p["payload"]["claims"]] == ["c1", "c2", "c3"]
    assert all(
        set(c) == {"alias", "label", "value", "kind", "confidence"} for c in p["payload"]["claims"]
    )
    blob = json.dumps(p)
    for a in attrs(s):
        assert a["id"] not in blob  # no attribute ids leave the server
    assert p["instructions"] and len(p["payload_hash"]) == 64
    inferred = next(c for c in p["payload"]["claims"] if c["label"] == "Maps")
    assert inferred["kind"] == "inferred" and inferred["confidence"] == "0.400"


def test_only_the_selected_statements_are_ever_sent(ai):
    s, provider = ai
    assert ask(s, pick(s, "Folklore", "Maps")).status_code == 201
    sent = json.dumps(provider.text_calls[0])
    assert "Folklore" in sent and "Maps" in sent
    for other in ("Night walks", "Write a novel", "Walks at night", "finish a novel"):
        assert other not in sent


def test_the_request_carries_no_evidence_provider_names_or_ids(ai):
    s, provider = ai
    ask(s, pick(s, "Folklore", "Maps"))
    sent = json.dumps(provider.text_calls[0]).lower()
    for word in ("claude", "chatgpt", "evidence", "quote", "provider"):
        assert word not in sent
    for a in attrs(s):
        assert a["id"] not in sent


def test_a_changed_payload_hash_sends_nothing(ai):
    s, provider = ai
    ids = pick(s, *LABELS)
    r = ask(s, ids, payload_hash="0" * 64)
    assert r.status_code == 409 and r.json()["code"] == "payload_changed"
    assert provider.text_calls == []


def test_payload_hash_is_bound_to_the_selection(ai):
    s, provider = ai
    p = preview(s, pick(s, "Folklore", "Maps"))
    r = post(s, "/api/cards/ai/proposals", {
        "attribute_ids": pick(s, "Folklore", "Write a novel"),
        "expected_identity_revision": p["identity_revision"], "payload_hash": p["payload_hash"]})  # fmt: skip
    assert r.status_code == 409 and provider.text_calls == []


def test_a_stale_identity_sends_nothing(ai):
    s, provider = ai
    r = ask(s, pick(s, *LABELS), expected_identity_revision=999)
    assert r.status_code == 409 and r.json()["code"] == "stale_identity"
    assert provider.text_calls == []


def test_removed_unknown_and_foreign_attributes_cannot_be_sent(ai):
    s, provider = ai
    gone = next(a for a in attrs(s) if a["label"] == "Night walks")
    assert (
        post(
            s,
            f"/api/identity/attributes/{gone['id']}/remove",
            {"expected_version": gone["version"]},
        ).status_code
        == 200
    )
    ids = pick(s, "Folklore")
    for bad in ([gone["id"]], ids + ["00000000-0000-4000-8000-0000000000aa"], ids + ids):
        r = post(s, "/api/cards/ai/preview", {"attribute_ids": bad})
        assert r.status_code == 422 and r.json()["code"] == "claims_unavailable", bad
    assert provider.text_calls == []
    # another user's attribute id is just as unavailable
    other = post(s, "/api/cards/ai/preview", {"attribute_ids": ids}, B)
    assert other.status_code == 422


def test_bodies_are_validated(ai):
    s, _ = ai
    for body in (
        {},
        {"attribute_ids": []},
        {"attribute_ids": ["x"]},
        {"attribute_ids": pick(s, "Folklore"), "extra": 1},
    ):
        assert post(s, "/api/cards/ai/preview", body).status_code == 422


# ---- generation and validation -------------------------------------------------------------


def test_proposals_are_grounded_stored_and_change_nothing_else(ai):
    s, provider = ai
    before = tables(s)
    body = made_proposals(s, LABELS)
    assert len(body["proposals"]) == 1 and body["rejected"] == []
    p = body["proposals"][0]
    assert p["status"] == "proposed" and p["provider"] == "fake" and p["model"] == "fake-text"
    assert p["content"]["title_source"] == "ai" and p["content"]["art"]["source"] == "ai"
    assert p["baseline"]["title_source"] == "engine"  # the deterministic card, for comparison
    assert tables(s) == before  # no identity table changed
    assert get(s, "/api/cards").json()["cards"] == []  # a proposal is not a card
    assert len(provider.text_calls) == 1
    row = s.admin.execute(
        "select request_id, usage, instruction_version from public.card_proposals"
    ).fetchone()
    assert row[0] == "req_fake_text" and row[1] == {"input_tokens": 11, "output_tokens": 7}
    assert row[2] == "card-copy-1"


def test_inferred_claims_keep_their_label_and_confidence(ai):
    s, _ = ai
    p = made_proposals(s, ("Folklore", "Maps"))["proposals"][0]
    maps = next(c for c in p["content"]["claims"] if c["label"] == "Maps")
    assert maps["kind"] == "inferred" and maps["confidence"] == "0.400"
    live = next(a for a in attrs(s) if a["label"] == "Maps")
    assert maps["attribute_id"] == live["id"] and maps["value"] == live["value"]


def test_unsupported_claims_are_rejected_and_not_stored(ai):
    s, provider = ai

    def bad(payload):
        good = grounded(payload, n=1)["proposals"][0]
        return {"proposals": [
            good | {"statements": [{"text": "Is a brave explorer of Paris.", "cites": ["c1"]}]},
            good | {"title": "Never folklore"},
            good | {"statements": [{"text": good["statements"][0]["text"], "cites": ["c9"]}]},
            "not an object",
            good,
        ]}  # fmt: skip

    provider.text_reply = bad
    body = made_proposals(s, ("Folklore", "Maps"))
    assert len(body["proposals"]) == 1
    assert sorted(body["rejected"]) == [
        "invalid_shape",
        "unknown_citation",
        "unsupported_claim",
        "unsupported_claim",
    ]
    assert count(s, "card_proposals") == 1
    assert "Paris" not in json.dumps(body)


def test_a_reply_with_nothing_usable_is_honest(ai):
    s, provider = ai
    provider.text_reply = {"proposals": [{"title": "x"}]}
    body = made_proposals(s)
    assert body["proposals"] == [] and body["rejected"] == ["invalid_shape"]
    provider.text_reply = {"unexpected": True}
    assert made_proposals(s)["rejected"] == ["invalid_shape"]


@pytest.mark.parametrize(
    ("error", "status"),
    [("provider_unavailable", 502), ("provider_timeout", 504), ("provider_rate_limited", 503),
     ("provider_quota", 503), ("moderation_blocked", 422), ("model_unavailable", 503),
     ("invalid_output", 502)],
)  # fmt: skip
def test_provider_failures_are_typed_and_store_nothing(ai, error, status):
    s, provider = ai
    provider.text_reply = ProviderError(error, "req_x", attempts=3)
    r = ask(s, pick(s, *LABELS))
    assert r.status_code == status and r.json()["code"] == error
    assert "req_x" not in r.text and SECRET not in r.text
    assert count(s, "card_proposals") == 0
    outcome = s.admin.execute("select outcome from public.ai_usage").fetchone()[0]
    assert outcome == ("failed" if error == "invalid_output" else "released")


def test_the_provider_is_never_called_while_a_connection_is_held(ai):
    s, provider = ai
    held = []

    def check(payload):
        held.append(s.database.pool.get_stats()["pool_available"])
        return grounded(payload)

    provider.text_reply = check
    made_proposals(s)
    assert held and held[0] >= 1  # the single-connection pool was free during the provider call


# ---- accept, edit, reject ------------------------------------------------------------------


def accept(s, pid, uid=A, **body):
    return post(s, f"/api/cards/ai/proposals/{pid}/accept", body, uid)


def test_accepting_creates_a_private_card_with_full_provenance(ai):
    s, _ = ai
    before = tables(s)
    p = made_proposals(s, LABELS)["proposals"][0]
    r = accept(s, p["id"])
    assert r.status_code == 200, r.text
    card = r.json()["card"]
    assert card["origin"] == "ai_proposed" and card["visibility"] == "private"
    assert card["content"] == p["content"] and card["freshness"] == "current"
    prov = card["provenance"]
    assert (
        prov["proposal_id"] == p["id"]
        and prov["provider"] == "fake"
        and prov["model"] == "fake-text"
    )
    assert prov["request_id"] == "req_fake_text" and prov["instruction_version"] == "card-copy-1"
    assert len(prov["payload_hash"]) == 64
    assert card["identity_revision"] == identity(s)["revision"]
    assert tables(s) == before
    assert (
        r.json()["proposal"]["status"] == "accepted"
        and r.json()["proposal"]["card_id"] == card["id"]
    )
    revs = get(s, f"/api/cards/{card['id']}/revisions").json()
    assert revs[0]["origin"] == "ai_proposed" and revs[0]["provenance"]["proposal_id"] == p["id"]


def test_a_decision_is_final(ai):
    s, _ = ai
    first, second = (made_proposals(s, ("Folklore", "Maps"))["proposals"][0],
                     made_proposals(s, ("Folklore", "Write a novel"))["proposals"][0])  # fmt: skip
    assert accept(s, first["id"]).status_code == 200
    again = accept(s, first["id"])
    assert again.status_code == 409 and again.json()["code"] == "proposal_decided"
    assert post(s, f"/api/cards/ai/proposals/{first['id']}/reject", {}).status_code == 409
    assert post(s, f"/api/cards/ai/proposals/{second['id']}/reject", {}).json() == {
        "status": "rejected"
    }
    assert accept(s, second["id"]).json()["code"] == "proposal_decided"
    assert count(s, "cards") == 1


def test_the_user_can_edit_before_accepting_and_edited_text_is_marked_theirs(ai):
    s, _ = ai
    p = made_proposals(s, LABELS)["proposals"][0]
    r = accept(s, p["id"], title="My own title")
    card = r.json()["card"]
    assert card["origin"] == "ai_edited"
    assert card["content"]["title"] == "My own title" and card["content"]["title_source"] == "user"
    assert card["content"]["description_source"] == "ai"
    assert accept(s, made_proposals(s, ("Folklore", "Maps"))["proposals"][0]["id"],
                  title="Bad\nline").status_code == 422  # fmt: skip


def test_user_text_still_passes_the_sensitive_filter(ai):
    s, _ = ai
    p = made_proposals(s, LABELS)["proposals"][0]
    r = accept(s, p["id"], description="Goes to church every week.")
    assert r.status_code == 422 and r.json()["code"] == "sensitive_category"
    assert accept(s, p["id"]).status_code == 200  # still undecided after the refusal


def test_accepting_after_the_identity_changed_is_refused(ai):
    s, _ = ai
    p = made_proposals(s, LABELS)["proposals"][0]
    a = next(x for x in attrs(s) if x["label"] == "Folklore")
    assert patch(s, f"/api/identity/attributes/{a['id']}",
                 {"expected_version": a["version"], "value": "Reads old stories."}).status_code == 200  # fmt: skip
    r = accept(s, p["id"])
    assert r.status_code == 409 and r.json()["code"] == "stale_proposal"
    assert count(s, "cards") == 0
    assert get(s, f"/api/cards/ai/proposals/{p['id']}").json()["status"] == "proposed"


def test_accepting_onto_an_existing_concept_adds_a_revision(ai):
    s, _ = ai
    p = made_proposals(s, ("Folklore", "Maps"))["proposals"][0]
    ids = {a["label"]: a["id"] for a in attrs(s)}
    made_cards = generate(s).json()["created"]
    same = [
        c
        for c in made_cards
        if {x["attribute_id"] for x in c["content"]["claims"]} == {ids["Folklore"], ids["Maps"]}
    ]
    if not same:
        pytest.skip("the engine made no card for this attribute set")
    card = same[0]
    no_version = accept(s, p["id"])
    assert (
        no_version.status_code == 422 and no_version.json()["code"] == "expected_version_required"
    )
    stale = accept(s, p["id"], expected_version=card["version"] + 5)
    assert stale.status_code == 409
    ok = accept(s, p["id"], expected_version=card["version"])
    assert ok.status_code == 200 and ok.json()["card"]["id"] == card["id"]
    assert ok.json()["card"]["revision"] == 2 and ok.json()["card"]["origin"] == "ai_proposed"
    first = get(s, f"/api/cards/{card['id']}/revisions/1").json()
    assert (
        first["origin"] == "generated" and first["content"] == card["content"]
    )  # revision 1 intact


def test_card_limit_applies_to_accepting(ai):
    s, _ = ai
    p = made_proposals(s, LABELS)["proposals"][0]
    for i in range(24):
        cid = s.admin.execute(
            "insert into public.cards (user_id, concept_key, lens) values (%s, %s, 'x')"
            " returning id",
            [A, f"{i:064x}"],
        ).fetchone()[0]
        claim = {"attribute_id": "00000000-0000-4000-8000-000000000001", "category": "custom",
                 "label": "L", "value": "V", "kind": "stated", "basis": "user_stated",
                 "confidence": None}  # fmt: skip
        s.admin.execute(
            "insert into public.card_revisions (user_id, card_id, revision, origin,"
            " identity_revision, identity_hash, variant, content, content_hash)"
            " values (%s, %s, 1, 'generated', 1, %s, 0, %s::jsonb, %s)",
            [A, cid, "a" * 64, json.dumps({"format": 1, "claims": [claim]}), "b" * 64],
        )
    r = accept(s, p["id"])
    assert r.status_code == 409 and r.json()["code"] == "card_limit"


def test_editing_an_ai_card_keeps_its_model_text_until_the_claims_change(ai):
    s, _ = ai
    card = accept(s, made_proposals(s, LABELS)["proposals"][0]["id"]).json()["card"]
    r = patch(
        s,
        f"/api/cards/{card['id']}",
        {"expected_version": card["version"], "art": {"palette": "bone"}},
    )
    content = r.json()["content"]
    assert content["description_source"] == "ai" and content["title_source"] == "ai"
    assert (
        content["art"]["source"] == "user"
        and content["description"] == card["content"]["description"]
    )
    fewer = [c["attribute_id"] for c in card["content"]["claims"]][:2]
    r2 = patch(
        s, f"/api/cards/{card['id']}", {"expected_version": r.json()["version"], "claim_ids": fewer}
    )
    assert (
        r2.json()["content"]["description_source"] == "engine"
    )  # model text is not carried to other claims


def test_regenerating_replaces_model_text_with_the_engine_and_says_so(ai):
    s, _ = ai
    card = accept(s, made_proposals(s, LABELS)["proposals"][0]["id"]).json()["card"]
    out = post(s, f"/api/cards/{card['id']}/regenerate", {
        "expected_version": card["version"], "expected_identity_revision": identity(s)["revision"]})  # fmt: skip
    body = out.json()
    assert out.status_code == 200 and body["ai_text_replaced"] is True
    assert body["card"]["content"]["title_source"] == "engine"
    first = get(s, f"/api/cards/{card['id']}/revisions/1").json()
    assert first["content"]["title_source"] == "ai" and first["provenance"]["proposal_id"]


# ---- ownership, deletion, erase, logs ------------------------------------------------------


def test_another_users_proposals_are_invisible(ai):
    s, _ = ai
    p = made_proposals(s)["proposals"][0]
    assert get(s, f"/api/cards/ai/proposals/{p['id']}", B).status_code == 404
    assert accept(s, p["id"], uid=B).status_code == 404
    assert post(s, f"/api/cards/ai/proposals/{p['id']}/reject", {}, B).status_code == 404
    assert get(s, "/api/cards/ai/proposals", B).json()["proposals"] == []
    assert get(s, f"/api/cards/ai/proposals/{p['id']}").status_code == 200


def test_listing_filters_by_status(ai):
    s, _ = ai
    p = made_proposals(s)["proposals"][0]
    assert [
        x["id"] for x in get(s, "/api/cards/ai/proposals?status=proposed").json()["proposals"]
    ] == [p["id"]]
    post(s, f"/api/cards/ai/proposals/{p['id']}/reject", {})
    assert get(s, "/api/cards/ai/proposals?status=proposed").json()["proposals"] == []
    assert len(get(s, "/api/cards/ai/proposals?status=rejected").json()["proposals"]) == 1
    assert get(s, "/api/cards/ai/proposals?status=nope").status_code == 422


def test_erasing_the_identity_deletes_proposals_and_ai_cards(ai):
    s, _ = ai
    accept(s, made_proposals(s, LABELS)["proposals"][0]["id"])
    made_proposals(s, ("Folklore", "Maps"))
    r = post(s, "/api/identity/erase", {"confirm": True})
    assert r.status_code == 200, r.text
    assert count(s, "card_proposals") == 0 and count(s, "cards") == 0


def test_deleting_a_card_keeps_the_proposal_record(ai):
    s, _ = ai
    card = accept(s, made_proposals(s, LABELS)["proposals"][0]["id"]).json()["card"]
    assert delete(s, f"/api/cards/{card['id']}").status_code == 200
    assert count(s, "card_proposals", "status = 'accepted'") == 1


def test_logs_never_contain_prompts_claims_or_model_output(ai, caplog):
    s, provider = ai
    caplog.set_level(logging.DEBUG)
    p = made_proposals(s, ("Folklore", "Maps"))["proposals"][0]
    accept(s, p["id"], title="Secret private title")
    text = caplog.text
    for forbidden in ("Folklore", "folk tales", "Collects old maps", "Secret private title", SECRET,
                      "instructions", provider.text_calls[0]["instructions"][:30]):  # fmt: skip
        assert forbidden not in text, forbidden


# ---- limits ---------------------------------------------------------------------------------


def test_per_minute_limit_returns_429_with_retry_after(rich):
    provider = FakeProvider()
    install(rich.app, provider, FakeStore(), ai_per_minute=2)
    ids = pick(rich, *LABELS)
    assert ask(rich, ids).status_code == 201
    assert ask(rich, ids).status_code == 201
    r = ask(rich, ids)
    assert r.status_code == 429 and r.json()["code"] == "rate_limited"
    assert int(r.headers["retry-after"]) >= 1 and r.json()["details"]["window"] == "minute"
    assert len(provider.text_calls) == 2  # the third never reached the provider
    assert get(rich, "/api/ai/status", B).json()["text"]["quota"]["minute"]["used"] == 0


def test_hourly_text_limit_and_release_after_provider_failure(rich):
    provider = FakeProvider()
    install(rich.app, provider, FakeStore(), ai_text_per_hour=2, ai_per_minute=10)
    ids = pick(rich, *LABELS)
    provider.text_reply = ProviderError("provider_unavailable")
    assert ask(rich, ids).status_code == 502
    assert ask(rich, ids).status_code == 502  # released: these did not use the allowance
    provider.text_reply = grounded
    assert ask(rich, ids).status_code == 201
    assert ask(rich, ids).status_code == 201
    r = ask(rich, ids)
    assert r.status_code == 429 and r.json()["details"]["window"] == "hour"


def test_concurrent_requests_cannot_exceed_the_limit(rich):
    from concurrent.futures import ThreadPoolExecutor

    provider = FakeProvider()
    install(rich.app, provider, FakeStore(), ai_per_minute=3)
    ids = pick(rich, *LABELS)
    p = preview(rich, ids)
    body = {"attribute_ids": ids, "expected_identity_revision": p["identity_revision"],
            "payload_hash": p["payload_hash"]}  # fmt: skip
    with ThreadPoolExecutor(8) as pool:
        codes = list(
            pool.map(lambda _: post(rich, "/api/cards/ai/proposals", body).status_code, range(8))
        )
    assert codes.count(201) == 3 and codes.count(429) == 5
    assert len(provider.text_calls) == 3
