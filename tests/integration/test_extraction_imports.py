"""Extraction import and review, on real PostgreSQL (Supabase shim) with locally signed JWTs.
The pasted documents are TEST-AUTHORED fixtures, not real assistant output. NOT real Supabase."""

import json
import logging
import uuid
from datetime import UTC, datetime

import pytest
from apiutil import Stack, add_user, bearer, build_app, db_settings, token_for
from extractionutil import FIXTURES, as_text, attribute, clone, document, fixture_doc, fixture_text
from fastapi.testclient import TestClient

from app.db.pool import Database

A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
PROVIDERS = ["chatgpt", "claude", "gemini", "generic_json"]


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


def issue(s: Stack, uid: uuid.UUID = A, provider: str = "claude") -> uuid.UUID:
    """Record an issued prompt directly (the prompt endpoint itself is tested separately)."""
    eid = uuid.uuid4()
    s.admin.execute(
        "insert into public.extraction_requests (id, user_id, provider, prompt_version)"
        " values (%s, %s, %s, '1')",
        [eid, uid, provider],
    )
    return eid


def post(s: Stack, doc_or_text, provider: str = "claude", uid: uuid.UUID = A):
    text = doc_or_text if isinstance(doc_or_text, str) else as_text(doc_or_text)
    return s.client.post(
        "/api/extraction/imports",
        json={"provider": provider, "text": text},
        headers=bearer(token_for(uid)),
    )


def review(s: Stack, eid: uuid.UUID, uid: uuid.UUID = A):
    return s.client.get(f"/api/extraction/imports/{eid}", headers=bearer(token_for(uid)))


def decide(s: Stack, did, body: dict, uid: uuid.UUID = A):
    return s.client.patch(
        f"/api/review/discoveries/{did}", json=body, headers=bearer(token_for(uid))
    )


def counts(s: Stack) -> tuple[int, int]:
    return (
        s.admin.execute("select count(*) from public.source_submissions").fetchone()[0],
        s.admin.execute("select count(*) from public.discoveries").fetchone()[0],
    )


# ---- valid imports for every provider --------------------------------------------------------
@pytest.mark.parametrize(
    ("provider", "name"),
    [
        ("chatgpt", "chatgpt-single"),
        ("claude", "claude-single"),
        ("gemini", "gemini-single"),
        ("generic_json", "generic-json-single"),
    ],
)
def test_valid_response_for_each_provider_is_imported_and_reviewable(stack, provider, name):
    eid = issue(stack, A, provider)
    r = post(stack, fixture_text(f"valid/{name}.json", eid), provider)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "imported" and body["discoveries_added"] == 3
    assert body["extraction"]["complete"] is True and body["extraction"]["total"] == 1
    got = review(stack, eid).json()
    by_id = {d["attr_id"]: d for d in got["discoveries"]}
    assert by_id["interest-folklore"]["basis"] == "explicit"
    assert by_id["communication-style-direct"]["basis"] == "inferred"
    assert all(d["status"] == "proposed" and d["visibility"] == "private" for d in by_id.values())
    assert all(d["source"]["provider"] == provider for d in by_id.values())
    assert got["unknowns"] == ["Whether this person works in a team."]


def test_mixed_evidence_is_classified_mixed_not_explicit(stack):
    eid = issue(stack)
    post(stack, fixture_text("valid/claude-single.json", eid))
    goal = next(
        d for d in review(stack, eid).json()["discoveries"] if d["attr_id"] == "goal-write-a-book"
    )
    assert goal["basis"] == "mixed"


def test_submission_preserves_provider_ids_timestamps_and_the_structured_payload(stack):
    eid = issue(stack)
    sent = fixture_doc("valid/claude-single.json", eid)
    assert post(stack, sent).status_code == 201
    row = stack.admin.execute(
        "select user_id, provider, extraction_id, chunk_index, chunk_total, schema_version,"
        " source_generated_at, document, payload_sha256, created_at from public.source_submissions"
    ).fetchone()
    assert row[:6] == (A, "claude", eid, 1, 1, "1.0")
    assert row[6] == datetime(2026, 1, 1, 12, 0, tzinfo=UTC) and row[9] is not None
    assert row[7] == sent  # nothing needed removing, so the stored payload equals what was sent
    assert len(row[8]) == 64


def test_raw_pasted_text_is_not_stored(stack):
    eid = issue(stack)
    post(stack, fixture_text("text/fenced-with-prose.txt", eid))
    dump = stack.admin.execute("select document::text from public.source_submissions").fetchone()[0]
    assert "Here is the analysis" not in dump and "braces like" not in dump


def test_json_inside_code_fences_and_prose_is_found(stack):
    eid = issue(stack)
    assert post(stack, fixture_text("text/fenced-with-prose.txt", eid)).status_code == 201


# ---- invalid input ---------------------------------------------------------------------------
EXPECTED = json.loads((FIXTURES / "invalid" / "expected.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_invalid_fixture_is_rejected_with_paths_and_nothing_is_stored(stack, name):
    eid = issue(stack)
    code, path = EXPECTED[name]
    r = post(stack, fixture_text(f"invalid/{name}.json", eid))
    assert r.status_code == 422 and r.json()["code"] == code
    assert path in {d["path"] for d in r.json()["details"]}
    assert counts(stack) == (0, 0)
    assert "Synthetic" not in r.text  # values are never echoed


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("", "empty_input"),
        ("   \n ", "empty_input"),
        ("I could not find anything to report.", "no_json_found"),
        ('{"schema_version": "1.0", "attributes": [],}', "invalid_json"),
        ("[1, 2, 3]", "not_an_object"),
        ('{"a":' * 30 + "1" + "}" * 30, "too_deep"),
        ("[" * 60000, "too_deep"),
    ],
)
def test_unreadable_input_has_a_typed_plain_error(stack, text, code):
    r = post(stack, text)
    assert r.status_code == 422 and r.json()["code"] == code
    assert "Traceback" not in r.text and r.json()["message"]


def test_truncated_and_trailing_comma_fixtures(stack):
    for name in ("truncated.txt", "trailing-comma.txt"):
        r = post(stack, (FIXTURES / "text" / name).read_text(encoding="utf-8"))
        assert r.json()["code"] == "invalid_json"


def test_prose_only_fixture(stack):
    r = post(stack, (FIXTURES / "text" / "prose-only.txt").read_text(encoding="utf-8"))
    assert r.json()["code"] == "no_json_found"


def test_oversized_bodies_are_refused(stack):
    big = "x" * 300_000
    r = stack.client.post(
        "/api/extraction/imports",
        json={"provider": "claude", "text": big},
        headers=bearer(token_for(A)),
    )
    assert r.status_code == 413 and r.json()["code"] == "payload_too_large"
    r = post(stack, "y" * 100_001)
    assert r.status_code == 422 and r.json()["code"] == "invalid_request"


@pytest.mark.parametrize(
    "extra", [{"user_id": str(B)}, {"owner": str(B)}, {"id": str(B)}, {"extraction_id": str(B)}]
)
def test_client_supplied_identity_fields_are_rejected(stack, extra):
    eid = issue(stack)
    r = stack.client.post(
        "/api/extraction/imports",
        json={"provider": "claude", "text": as_text(document(eid)), **extra},
        headers=bearer(token_for(A)),
    )
    assert r.status_code == 422 and counts(stack) == (0, 0)


def test_unknown_provider_is_rejected(stack):
    eid = issue(stack)
    r = post(stack, document(eid), provider="bard")
    assert r.status_code == 422 and r.json()["code"] == "invalid_request"


def test_requires_authentication(stack):
    eid = issue(stack)
    r = stack.client.post(
        "/api/extraction/imports", json={"provider": "claude", "text": as_text(document(eid))}
    )
    assert r.status_code == 401
    assert stack.client.get("/api/extraction/imports").status_code == 401
    assert stack.client.get(f"/api/extraction/imports/{eid}").status_code == 401
    assert counts(stack) == (0, 0)


# ---- credentials -----------------------------------------------------------------------------
@pytest.mark.parametrize(
    "secret",
    [
        "sk-" + "a1B2c3D4e5F6g7H8i9J0k1L2",
        "eyJhbGciOiJFUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2lnbmF0dXJlLXNpZw",
        "AKIAIOSFODNN7EXAMPLE",
        "-----BEGIN PRIVATE KEY-----",
        "password: correct-horse-9",
        "postgres://user:hunter2x@db.example.com/app",
    ],
)
def test_pasted_credentials_are_rejected_stored_nowhere_and_never_echoed(stack, secret, caplog):
    eid = issue(stack)
    caplog.set_level(logging.DEBUG)
    doc = document(eid, attributes=[attribute(value=f"Note {secret} here")])
    r = post(stack, doc)
    assert r.status_code == 422 and r.json()["code"] == "secret_detected"
    assert secret not in r.text and secret not in caplog.text
    assert counts(stack) == (0, 0)


def test_credential_in_prose_around_the_json_is_also_refused(stack):
    eid = issue(stack)
    text = "my api_key = abcdef123456\n" + as_text(document(eid))
    assert post(stack, text).json()["code"] == "secret_detected"


def test_ordinary_text_that_mentions_passwords_is_accepted(stack):
    eid = issue(stack)
    doc = document(
        eid, attributes=[attribute(label="Password manager fan", value="Uses a password manager.")]
    )
    assert post(stack, doc).status_code == 201


# ---- logging ---------------------------------------------------------------------------------
def test_pasted_content_is_never_logged(stack, caplog):
    caplog.set_level(logging.DEBUG)
    eid = issue(stack)
    marker = "ZEBRA-MARKER-4471"
    ok = document(eid, attributes=[attribute(value=f"Collects {marker} stamps.")])
    assert post(stack, ok).status_code == 201
    bad = clone(ok)
    bad["attributes"][0]["confidence"] = 9
    assert post(stack, bad).status_code == 422
    assert marker not in caplog.text


# ---- ownership and extraction ids ------------------------------------------------------------
def test_unknown_extraction_id_is_refused(stack):
    r = post(stack, document(uuid.uuid4()))
    assert r.status_code == 422 and r.json()["code"] == "unknown_extraction"
    assert counts(stack) == (0, 0)


def test_another_users_extraction_id_cannot_be_used(stack):
    eid = issue(stack, A)
    r = post(stack, document(eid), uid=B)
    assert r.status_code == 422 and r.json()["code"] == "unknown_extraction"
    assert counts(stack) == (0, 0)


def test_other_users_cannot_read_an_import_or_its_discoveries(stack):
    eid = issue(stack, A)
    post(stack, fixture_doc("valid/claude-single.json", eid))
    assert review(stack, eid, B).status_code == 404
    assert stack.client.get("/api/extraction/imports", headers=bearer(token_for(B))).json() == []
    did = review(stack, eid).json()["discoveries"][0]["id"]
    assert decide(stack, did, {"action": "reject"}, B).status_code == 404
    assert (
        stack.admin.execute(
            "select count(*) from public.discoveries where status='rejected'"
        ).fetchone()[0]
        == 0
    )


def test_a_user_can_have_the_same_attribute_ids_as_another_user(stack):
    ea, eb = issue(stack, A), issue(stack, B)
    assert post(stack, document(ea)).status_code == 201
    assert post(stack, document(eb), uid=B).status_code == 201
    assert len(review(stack, ea).json()["discoveries"]) == 1
    assert len(review(stack, eb, B).json()["discoveries"]) == 1


def test_provider_mismatch_between_selection_and_response(stack):
    eid = issue(stack, A, "claude")
    r = post(stack, document(eid, "claude"), provider="gemini")
    assert r.status_code == 422 and r.json()["code"] == "provider_mismatch"


def test_provider_mismatch_between_issued_prompt_and_response(stack):
    eid = issue(stack, A, "claude")
    r = post(stack, document(eid, "gemini", [attribute(provider="gemini")]), provider="gemini")
    assert r.status_code == 422 and r.json()["code"] == "provider_mismatch"
    assert counts(stack) == (0, 0)


# ---- chunks ----------------------------------------------------------------------------------
def chunk_doc(eid, i, n=3, attrs=None):
    base = [attribute(f"interest-part-{i}", label=f"Part {i}", value=f"Value {i}.")]
    return document(eid, attributes=attrs if attrs is not None else base, chunk=(i, n))


@pytest.mark.parametrize("order", [(1, 2, 3), (3, 2, 1), (2, 3, 1), (2, 1, 3)])
def test_chunks_may_arrive_in_any_order_and_completion_is_reported(stack, order):
    eid = issue(stack)
    last = None
    for step, i in enumerate(order, start=1):
        r = post(stack, chunk_doc(eid, i))
        assert r.status_code == 201
        ext = r.json()["extraction"]
        assert ext["received"] == sorted(order[:step])
        assert ext["missing"] == [n for n in (1, 2, 3) if n not in order[:step]]
        assert ext["complete"] is (step == 3)
        last = ext
    assert last["complete"] and last["total"] == 3
    assert len(review(stack, eid).json()["discoveries"]) == 3


def test_missing_chunk_is_visible_in_review_and_list(stack):
    eid = issue(stack)
    post(stack, chunk_doc(eid, 1))
    post(stack, chunk_doc(eid, 3))
    ext = review(stack, eid).json()["extraction"]
    assert ext["missing"] == [2] and ext["complete"] is False
    listed = stack.client.get("/api/extraction/imports", headers=bearer(token_for(A))).json()
    assert listed[0]["missing"] == [2] and listed[0]["discovery_counts"] == {"proposed": 2}


def test_same_chunk_again_is_idempotent(stack):
    eid = issue(stack)
    first = post(stack, chunk_doc(eid, 1))
    before = counts(stack)
    for _ in range(3):
        again = post(stack, chunk_doc(eid, 1))
        assert again.status_code == 200
        body = again.json()
        assert body["status"] == "already_imported" and body["discoveries_added"] == 0
        assert body["submission_id"] == first.json()["submission_id"]
    assert counts(stack) == before


def test_identical_content_with_different_formatting_is_still_a_retry(stack):
    eid = issue(stack)
    doc = chunk_doc(eid, 1)
    post(stack, doc)
    reordered = json.dumps(dict(reversed(list(doc.items()))), separators=(",", ":"))
    assert post(stack, reordered).json()["status"] == "already_imported"
    assert post(stack, as_text(doc, "fenced")).json()["status"] == "already_imported"


def test_a_retry_keeps_the_users_decisions(stack):
    eid = issue(stack)
    doc = chunk_doc(eid, 1)
    post(stack, doc)
    did = review(stack, eid).json()["discoveries"][0]["id"]
    decide(stack, did, {"action": "reject"})
    post(stack, doc)
    assert review(stack, eid).json()["discoveries"][0]["status"] == "rejected"


def test_same_chunk_with_different_content_is_a_conflict_and_changes_nothing(stack):
    eid = issue(stack)
    post(stack, chunk_doc(eid, 1))
    before = counts(stack)
    other = chunk_doc(
        eid, 1, attrs=[attribute("interest-other", label="Other", value="Different.")]
    )
    r = post(stack, other)
    assert r.status_code == 409 and r.json()["code"] == "chunk_conflict"
    assert counts(stack) == before
    assert [d["attr_id"] for d in review(stack, eid).json()["discoveries"]] == ["interest-part-1"]


def test_total_must_agree_across_chunks(stack):
    eid = issue(stack)
    post(stack, chunk_doc(eid, 1, 3))
    r = post(stack, chunk_doc(eid, 2, 4))
    assert r.status_code == 422 and r.json()["code"] == "chunk_total_mismatch"
    assert counts(stack)[0] == 1


def test_repeated_attribute_across_chunks_is_not_added_twice(stack):
    eid = issue(stack)
    post(stack, chunk_doc(eid, 1, 2, [attribute("interest-folklore")]))
    r = post(
        stack,
        chunk_doc(
            eid, 2, 2, [attribute("interest-folklore", value="  Likes  reading folk tales. ")]
        ),
    )
    body = r.json()
    assert body["discoveries_added"] == 0
    assert [w["code"] for w in body["warnings"]] == ["repeated_attribute"]
    assert len(review(stack, eid).json()["discoveries"]) == 1


def test_conflicting_values_for_one_attribute_are_flagged_with_both_evidence(stack):
    eid = issue(stack)
    post(stack, chunk_doc(eid, 1, 2, [attribute("communication-style", value="Direct and brief.")]))
    post(
        stack,
        chunk_doc(eid, 2, 2, [attribute("communication-style", value="Careful and indirect.")]),
    )
    items = review(stack, eid).json()["discoveries"]
    assert len(items) == 2 and all(d["conflict"] for d in items)
    assert {d["value"] for d in items} == {"Direct and brief.", "Careful and indirect."}
    assert all(d["evidence"] for d in items)


def test_no_conflict_is_reported_without_evidence_of_one(stack):
    eid = issue(stack)
    post(stack, chunk_doc(eid, 1, 2))
    post(stack, chunk_doc(eid, 2, 2))
    assert not any(d["conflict"] for d in review(stack, eid).json()["discoveries"])


def test_total_attribute_cap_per_extraction(stack):
    eid = issue(stack)

    def many(lo, hi):
        return [attribute(f"interest-n{i}", label=f"N{i}", value=f"V{i}.") for i in range(lo, hi)]

    assert post(stack, chunk_doc(eid, 1, 2, many(0, 40))).status_code == 201
    r = post(stack, chunk_doc(eid, 2, 2, many(40, 70)))
    assert r.status_code == 422 and r.json()["code"] == "too_many_attributes"
    assert counts(stack) == (1, 40)


def test_chunks_of_two_extractions_never_mix(stack):
    e1, e2 = issue(stack), issue(stack)
    post(stack, chunk_doc(e1, 1, 2))
    post(stack, chunk_doc(e2, 2, 2))
    assert review(stack, e1).json()["extraction"]["received"] == [1]
    assert review(stack, e2).json()["extraction"]["received"] == [2]


# ---- sanitising ------------------------------------------------------------------------------
def test_sensitive_attributes_are_dropped_reported_by_id_and_not_stored(stack):
    eid = issue(stack)
    doc = document(
        eid,
        attributes=[
            attribute("interest-folklore"),
            attribute("trait-faith", label="Devout Christian", value="Attends church weekly."),
            attribute("trait-health", label="Health", value="Was diagnosed with depression."),
        ],
    )
    r = post(stack, doc)
    body = r.json()
    assert body["discoveries_added"] == 1
    dropped = {w["attribute_id"] for w in body["warnings"] if w["code"] == "dropped_sensitive"}
    assert dropped == {"trait-faith", "trait-health"}
    assert "Christian" not in r.text and "depression" not in r.text
    stored = stack.admin.execute("select document::text from public.source_submissions").fetchone()[
        0
    ]
    assert "Christian" not in stored and "depression" not in stored


def test_claimed_status_and_visibility_are_overridden(stack):
    eid = issue(stack)
    doc = document(eid, attributes=[attribute(status="confirmed", visibility="public")])
    r = post(stack, doc)
    assert "defaults_overridden" in [w["code"] for w in r.json()["warnings"]]
    d = review(stack, eid).json()["discoveries"][0]
    assert d["status"] == "proposed" and d["visibility"] == "private"
    stored = stack.admin.execute("select document from public.source_submissions").fetchone()[0]
    assert stored["attributes"][0]["visibility"] == "private"


# ---- prompt endpoint records what it issues --------------------------------------------------
def test_an_issued_prompt_can_be_used_to_import(stack):
    h = bearer(token_for(A))
    stack.client.put("/api/me/profile", json={"display_name": "Ada", "interests": []}, headers=h)
    p = stack.client.get("/api/extraction/prompt", params={"provider": "gemini"}, headers=h).json()
    row = stack.admin.execute(
        "select provider, user_id from public.extraction_requests where id=%s", [p["extraction_id"]]
    ).fetchone()
    assert row == ("gemini", A)
    doc = document(p["extraction_id"], "gemini", [attribute(provider="gemini")])
    assert post(stack, doc, provider="gemini").status_code == 201


# ---- review decisions ------------------------------------------------------------------------
@pytest.fixture
def one(stack):
    eid = issue(stack)
    post(stack, fixture_text("valid/claude-single.json", eid))
    items = {d["attr_id"]: d for d in review(stack, eid).json()["discoveries"]}
    return stack, eid, items


def test_confirm_marks_confirmed_and_keeps_basis_and_provenance(one):
    s, eid, items = one
    inferred = items["communication-style-direct"]
    r = decide(s, inferred["id"], {"action": "confirm"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "confirmed" and body["basis"] == "inferred"
    assert body["evidence"] == inferred["evidence"] and body["source"] == inferred["source"]


def test_inferred_items_are_proposed_not_confirmed_until_the_user_acts(one):
    _, _, items = one
    assert items["communication-style-direct"]["basis"] == "inferred"
    assert all(d["status"] == "proposed" for d in items.values())


def test_edit_changes_text_marks_edited_and_keeps_the_original(one):
    s, _, items = one
    d = items["interest-folklore"]
    r = decide(
        s, d["id"], {"action": "edit", "label": " Fairy tales ", "value": "Loves old fairy tales."}
    )
    body = r.json()
    assert (body["status"], body["label"], body["value"]) == (
        "edited",
        "Fairy tales",
        "Loves old fairy tales.",
    )
    assert (body["original_label"], body["original_value"]) == (d["label"], d["value"])
    edited_at = s.admin.execute(
        "select edited_at from public.discoveries where id=%s", [d["id"]]
    ).fetchone()[0]
    assert edited_at is not None


def test_confirming_an_edited_discovery_keeps_it_edited(one):
    s, _, items = one
    d = items["interest-folklore"]
    decide(s, d["id"], {"action": "edit", "label": "Tales", "value": "Tales again."})
    assert decide(s, d["id"], {"action": "confirm"}).json()["status"] == "edited"


def test_reject_then_restore_by_confirming(one):
    s, _, items = one
    did = items["goal-write-a-book"]["id"]
    assert decide(s, did, {"action": "reject"}).json()["status"] == "rejected"
    assert decide(s, did, {"action": "confirm"}).json()["status"] == "confirmed"


def test_decisions_persist(one):
    s, eid, items = one
    decide(s, items["interest-folklore"]["id"], {"action": "confirm"})
    decide(s, items["goal-write-a-book"]["id"], {"action": "reject"})
    got = {d["attr_id"]: d["status"] for d in review(s, eid).json()["discoveries"]}
    assert got == {"interest-folklore": "confirmed", "goal-write-a-book": "rejected",
                   "communication-style-direct": "proposed"}  # fmt: skip
    counts_ = s.client.get("/api/extraction/imports", headers=bearer(token_for(A))).json()[0][
        "discovery_counts"
    ]
    assert counts_ == {"confirmed": 1, "rejected": 1, "proposed": 1}


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"action": "edit", "label": "", "value": "x"}, "invalid_request"),
        ({"action": "edit", "label": "x", "value": "  "}, "invalid_request"),
        ({"action": "edit", "label": "x" * 81, "value": "v"}, "invalid_request"),
        ({"action": "edit", "label": "x", "value": "v" * 401}, "invalid_request"),
        ({"action": "edit", "label": "two\nlines", "value": "v"}, "invalid_request"),
        (
            {"action": "edit", "label": "ok", "value": "sk-" + "a1B2c3D4e5F6g7H8i9J0k1L2"},
            "secret_detected",
        ),
        (
            {"action": "edit", "label": "Folklore", "value": "Likes reading folk tales."},
            "no_change",
        ),
        ({"action": "edit"}, "invalid_request"),
    ],
)
def test_invalid_edits_are_rejected_and_change_nothing(one, body, code):
    s, _, items = one
    d = items["interest-folklore"]
    r = decide(s, d["id"], body)
    assert r.status_code == 422 and r.json()["code"] == code
    row = s.admin.execute(
        "select label, value, status from public.discoveries where id=%s", [d["id"]]
    ).fetchone()
    assert row == (d["label"], d["value"], "proposed")


@pytest.mark.parametrize(
    "body",
    [
        {"action": "publish"},
        {"action": "confirm", "visibility": "public"},
        {"action": "confirm", "status": "confirmed"},
        {"action": "confirm", "user_id": str(B)},
    ],
)
def test_unknown_actions_and_fields_are_refused(one, body):
    s, _, items = one
    r = decide(s, items["interest-folklore"]["id"], body)
    assert r.status_code == 422
    assert s.admin.execute("select visibility from public.discoveries").fetchone()[0] == "private"


def test_unknown_discovery_and_missing_auth(one):
    s, _, items = one
    assert decide(s, uuid.uuid4(), {"action": "confirm"}).status_code == 404
    r = s.client.patch(
        f"/api/review/discoveries/{items['interest-folklore']['id']}", json={"action": "confirm"}
    )
    assert r.status_code == 401


# ---- deletion (spec 03 task 3.8) -------------------------------------------------------------
def delete(s: Stack, eid, uid: uuid.UUID = A):
    return s.client.delete(f"/api/extraction/imports/{eid}", headers=bearer(token_for(uid)))


def rows(s: Stack, eid) -> tuple[int, int, int]:
    q = "select count(*) from public.{} where {} = %s"
    return tuple(
        s.admin.execute(q.format(t, c), [eid]).fetchone()[0]
        for t, c in (
            ("extraction_requests", "id"),
            ("source_submissions", "extraction_id"),
            ("discoveries", "extraction_id"),
        )
    )  # fmt: skip


def test_owner_deletes_an_import_with_its_chunks_and_discoveries(stack):
    eid, keep = issue(stack), issue(stack)
    assert (
        post(stack, document(eid, chunk=(1, 2), attributes=[attribute("interest-a")])).status_code
        == 201
    )
    assert (
        post(stack, document(eid, chunk=(2, 2), attributes=[attribute("interest-b")])).status_code
        == 201
    )
    post(stack, fixture_text("valid/claude-single.json", keep))
    kept_before = review(stack, keep).json()
    r = delete(stack, eid)
    assert r.status_code == 200
    assert r.json() == {
        "extraction_id": str(eid),
        "submissions_deleted": 2,
        "discoveries_deleted": 2,
    }
    assert rows(stack, eid) == (0, 0, 0)  # no orphaned request, chunk or discovery
    assert review(stack, keep).json() == kept_before  # another import is untouched


def test_deleted_import_is_gone_from_list_review_and_decisions(stack):
    eid = issue(stack)
    post(stack, fixture_text("valid/claude-single.json", eid))
    did = review(stack, eid).json()["discoveries"][0]["id"]
    listed = stack.client.get("/api/extraction/imports", headers=bearer(token_for(A)))
    assert [e["extraction_id"] for e in listed.json()] == [str(eid)]
    assert delete(stack, eid).status_code == 200
    listed = stack.client.get("/api/extraction/imports", headers=bearer(token_for(A)))
    assert listed.json() == []
    r = review(stack, eid)
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert decide(stack, did, {"action": "confirm"}).status_code == 404


def test_repeated_delete_is_a_404_and_changes_nothing(stack):
    eid, other = issue(stack), issue(stack)
    post(stack, fixture_text("valid/claude-single.json", eid))
    post(stack, fixture_text("valid/claude-single.json", other))
    assert delete(stack, eid).status_code == 200
    again = delete(stack, eid)
    assert again.status_code == 404 and again.json()["code"] == "not_found"
    assert rows(stack, other)[1:] == (1, 3)


def test_another_user_cannot_delete_and_cannot_tell_it_exists(stack):
    eid = issue(stack, A)
    post(stack, fixture_text("valid/claude-single.json", eid))
    before = rows(stack, eid)
    cross = delete(stack, eid, B)
    missing = delete(stack, uuid.uuid4(), B)
    assert cross.status_code == missing.status_code == 404
    assert cross.json()["code"] == missing.json()["code"] == "not_found"
    assert rows(stack, eid) == before
    assert len(review(stack, eid).json()["discoveries"]) == 3


def test_delete_requires_authentication_and_a_valid_id(stack):
    eid = issue(stack)
    r = stack.client.delete(f"/api/extraction/imports/{eid}")
    assert r.status_code == 401
    r = stack.client.delete("/api/extraction/imports/not-a-uuid", headers=bearer(token_for(A)))
    assert r.status_code == 422
    assert rows(stack, eid)[0] == 1


def test_an_issued_prompt_with_no_import_can_be_deleted_and_leaves_nothing(stack):
    eid = issue(stack)
    r = delete(stack, eid)
    assert r.status_code == 200
    assert r.json()["submissions_deleted"] == 0 and r.json()["discoveries_deleted"] == 0
    assert rows(stack, eid) == (0, 0, 0)


def test_a_deleted_extraction_cannot_be_imported_again(stack):
    eid = issue(stack)
    text = fixture_text("valid/claude-single.json", eid)
    post(stack, text)
    delete(stack, eid)
    r = post(stack, text)
    assert r.status_code == 422 and r.json()["code"] == "unknown_extraction"
    assert rows(stack, eid) == (0, 0, 0)


def test_rejected_discoveries_stay_while_a_deleted_import_vanishes(stack):
    keep, gone = issue(stack), issue(stack)
    post(stack, fixture_text("valid/claude-single.json", keep))
    post(stack, fixture_text("valid/claude-single.json", gone))
    items = review(stack, keep).json()["discoveries"]
    assert decide(stack, items[0]["id"], {"action": "reject"}).status_code == 200
    delete(stack, gone)
    after = review(stack, keep)
    assert after.status_code == 200
    by_id = {d["id"]: d for d in after.json()["discoveries"]}
    assert by_id[items[0]["id"]]["status"] == "rejected"  # rejected is still visible and restorable
    assert review(stack, gone).status_code == 404  # deleted is gone
    # Provenance of every surviving discovery is intact.
    for d in by_id.values():
        assert d["source"]["extraction_id"] == str(keep) and d["source"]["provider"] == "claude"
        assert d["evidence"] and d["original_value"]


def test_delete_does_not_log_content_or_ids_of_discoveries(stack, caplog):
    caplog.set_level(logging.DEBUG)
    eid = issue(stack)
    post(stack, fixture_text("valid/claude-single.json", eid))
    caplog.clear()
    delete(stack, eid)
    assert "Folklore" not in caplog.text and "folk tales" not in caplog.text
