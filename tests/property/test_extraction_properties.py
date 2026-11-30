"""Property tests: parser totality, chunk assembly, idempotency and ownership."""

import json
import uuid

from apiutil import PROPERTY_USERS, bearer, build_app, token_for
from extractionutil import attribute, document
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.extraction.imports import chunk_status
from app.extraction.parser import ParseError, extract_json
from app.extraction.repository import canonical_sha256
from app.identity.validation import classify_basis, validate_document
from app.privacy.secrets import contains_secret

CFG = settings(max_examples=200, deadline=None)
DB_CFG = settings(
    max_examples=25, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
TEXT = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=300)


# ---- parser ----------------------------------------------------------------------------------
@CFG
@given(TEXT)
def test_extract_json_never_raises(text):
    result = extract_json(text)
    assert isinstance(result, (dict, ParseError))


@CFG
@given(prefix=TEXT, suffix=TEXT, fenced=st.booleans(), values=st.lists(TEXT, max_size=4))
def test_an_embedded_document_is_recovered_from_surrounding_prose(prefix, suffix, fenced, values):
    attrs = [
        attribute(f"interest-{i}", label=f"L{i}", value=v or "v") for i, v in enumerate(values)
    ]
    doc = document(uuid.uuid4(), attributes=attrs)
    raw = json.dumps(doc, indent=2)
    body = f"```json\n{raw}\n```" if fenced else raw
    # Prose that itself contains an identity-like object could legitimately win, so keep it out.
    if "schema_version" in prefix + suffix or "attributes" in prefix + suffix:
        return
    found = extract_json(f"{prefix}\n{body}\n{suffix}")
    if isinstance(found, dict) and found != doc:
        # Only possible when the prose contained its own balanced JSON object that came first.
        assert "{" in prefix
    else:
        assert found == doc


@CFG
@given(st.recursive(st.none() | st.booleans() | st.integers() | st.text(max_size=8),
                    lambda c: st.lists(c, max_size=3) | st.dictionaries(st.text(max_size=5), c, max_size=3),
                    max_leaves=15))  # fmt: skip
def test_validation_never_raises_on_arbitrary_json(value):
    assert isinstance(validate_document(value), list)


@CFG
@given(TEXT)
def test_secret_detection_is_total(text):
    assert isinstance(contains_secret(text), bool)


# ---- canonical hash --------------------------------------------------------------------------
@CFG
@given(st.dictionaries(st.text(max_size=5), st.integers() | st.text(max_size=5), max_size=6))
def test_hash_ignores_key_order(d):
    shuffled = dict(reversed(list(d.items())))
    assert canonical_sha256(d) == canonical_sha256(shuffled)


# ---- chunk status ----------------------------------------------------------------------------
@CFG
@given(total=st.integers(1, 10), data=st.data())
def test_chunk_status_is_independent_of_order_and_repeats(total, data):
    received = data.draw(st.lists(st.integers(1, total), max_size=25))
    a = chunk_status(uuid.uuid4(), "claude", total, received)
    b = chunk_status(a.extraction_id, "claude", total, list(reversed(received)) + received)
    assert a == b
    assert a.complete == (set(received) == set(range(1, total + 1)))
    assert sorted(a.received + a.missing) == list(range(1, total + 1))


@CFG
@given(st.lists(st.sampled_from(["quote", "observation", "inference"]), min_size=1, max_size=5))
def test_inference_only_evidence_is_never_explicit(kinds):
    basis = classify_basis([{"kind": k} for k in kinds])
    assert (basis == "explicit") == ("inference" not in kinds)
    assert (basis == "inferred") == (set(kinds) == {"inference"})


# ---- API: arrival order, replays and ownership ----------------------------------------------
USERS = list(PROPERTY_USERS)


def make_client(shared_database) -> TestClient:
    return TestClient(build_app(shared_database), raise_server_exceptions=False)


def issue(admin, uid) -> uuid.UUID:
    eid = uuid.uuid4()
    admin.execute(
        "insert into public.extraction_requests (id, user_id, provider, prompt_version)"
        " values (%s, %s, 'claude', '1')",
        [eid, uid],
    )
    return eid


@DB_CFG
@given(total=st.integers(1, 4), data=st.data())
def test_any_arrival_order_with_replays_gives_the_same_complete_state(
    shared_db, shared_database, total, data
):
    client = make_client(shared_database)
    uid = USERS[0]
    eid = issue(shared_db, uid)
    indexes = list(range(1, total + 1))
    arrivals = data.draw(st.permutations(indexes))
    replays = data.draw(st.lists(st.sampled_from(indexes), max_size=6))
    sequence = list(arrivals) + replays
    seen: set[int] = set()
    for i in sequence:
        doc = document(
            eid,
            attributes=[attribute(f"interest-p{i}", label=f"P{i}", value=f"V{i}.")],
            chunk=(i, total),
        )
        r = client.post(
            "/api/extraction/imports",
            json={"provider": "claude", "text": json.dumps(doc)},
            headers=bearer(token_for(uid)),
        )
        assert r.status_code == (200 if i in seen else 201)
        seen.add(i)
    got = client.get(f"/api/extraction/imports/{eid}", headers=bearer(token_for(uid))).json()
    assert got["extraction"]["complete"] is True and got["extraction"]["received"] == indexes
    assert sorted(d["attr_id"] for d in got["discoveries"]) == sorted(
        f"interest-p{i}" for i in indexes
    )


@DB_CFG
@given(owner=st.integers(0, 2), intruder=st.integers(0, 2))
def test_only_the_issuing_user_can_import_or_read(shared_db, shared_database, owner, intruder):
    client = make_client(shared_database)
    eid = issue(shared_db, USERS[owner])
    doc = document(eid, attributes=[attribute(f"interest-o{owner}")])
    r = client.post(
        "/api/extraction/imports",
        json={"provider": "claude", "text": json.dumps(doc)},
        headers=bearer(token_for(USERS[intruder])),
    )
    if owner == intruder:
        assert r.status_code == 201
    else:
        assert r.status_code == 422 and r.json()["code"] == "unknown_extraction"
        mine = client.get(
            f"/api/extraction/imports/{eid}", headers=bearer(token_for(USERS[intruder]))
        )
        assert mine.status_code == 404
