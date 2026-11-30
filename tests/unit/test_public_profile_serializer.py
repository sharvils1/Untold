"""Public profile serializer and handle rules (spec 09). Pure; no database."""

import json
import uuid

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.privacy.public_profile import build_public_body, content_hash, etag, is_empty
from app.profiles.handles import lookup_handle

SECRET = "TOP-SECRET-EVIDENCE"
EXTRA = ("evidence", "user_id", "email", "storage_path", "provenance", "sources", "avatar_id")


def attr(**over):
    return {"id": str(uuid.uuid4()), "category": "interest", "label": "Folklore",
            "value": "Likes folk tales.", "status": "confirmed", "visibility": "public",
            "support": "supported"} | over  # fmt: skip


def card(**over):
    return {"id": str(uuid.uuid4()), "lens": "Interest", "title": "Folklore", "description": "A card.",
            "claims": [{"category": "interest", "label": "Folklore", "value": "Likes folk tales.",
                        "kind": "stated"}],
            "art": {"palette": "ink", "motif": "moon", "composition": "framed", "seed": "0a1b2c3d"}
            } | over  # fmt: skip


def raw(**over):
    return {"handle": "ghost", "published_at": "2026-01-01T00:00:00+00:00", "display_name": None,
            "introduction": None, "interests": [], "attributes": [], "cards": [],
            "has_avatar": False} | over  # fmt: skip


def test_extra_fields_never_reach_the_body():
    a = attr() | {k: SECRET for k in EXTRA}
    c = card() | {k: SECRET for k in EXTRA}
    c["claims"][0] |= {k: SECRET for k in EXTRA}
    c["art"] |= {k: SECRET for k in EXTRA}
    body = build_public_body(raw(attributes=[a], cards=[c]) | {k: SECRET for k in EXTRA})
    assert SECRET not in json.dumps(body)
    assert set(body["attributes"][0]) == {"id", "category", "label", "value"}


def test_non_public_attributes_are_dropped_even_if_the_database_sent_them():
    rows = [attr(visibility="private"), attr(visibility="connections"), attr(status="removed"),
            attr(support="source_rejected"), attr(support="source_deleted"), attr()]  # fmt: skip
    body = build_public_body(raw(attributes=rows))
    assert len(body["attributes"]) == 1


def test_malformed_cards_fail_closed():
    bad = [
        card(title=""), card(claims=[]), card(art={"palette": "ink"}),
        card(art=card()["art"] | {"palette": "nope"}), card(art=card()["art"] | {"seed": "xyz"}),
        card(claims=[{"category": "a", "label": "b", "value": "c", "kind": "weird"}]),
        card(description="two\nlines"), "not a card", None,
    ]  # fmt: skip
    assert build_public_body(raw(cards=bad))["cards"] == []


def test_at_most_six_cards():
    assert len(build_public_body(raw(cards=[card() for _ in range(9)]))["cards"]) == 6


def test_hash_ignores_publication_time_and_etag_does_not():
    a = build_public_body(raw(attributes=[attr(id="1")]))
    b = build_public_body(raw(attributes=[attr(id="1")], published_at="2027-01-01T00:00:00+00:00"))
    assert content_hash(a) == content_hash(b) and etag(a) != etag(b)
    assert content_hash(a) != content_hash(build_public_body(raw()))


def test_unknown_interests_and_sensitive_introductions_are_dropped():
    body = build_public_body(
        raw(interests=["music", "not-real"], introduction="I am a devout christian.")
    )
    assert [i["id"] for i in body["interests"]] == ["music"] and body["introduction"] is None


def test_empty_detection():
    assert is_empty(build_public_body(raw()))
    assert not is_empty(build_public_body(raw(has_avatar=True)))


def test_lookup_handle():
    assert lookup_handle("GhostWriter") == "ghostwriter"
    for bad in ("a", "x" * 25, "a b", "a/b", "", "..", "ab\n"):
        assert lookup_handle(bad) is None


junk = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(max_size=20),
    lambda c: st.lists(c, max_size=3) | st.dictionaries(st.text(max_size=8), c, max_size=4),
    max_leaves=12,
)


@settings(max_examples=200, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(
    rows=st.lists(
        st.fixed_dictionaries(
            {
                "visibility": st.sampled_from(["private", "connections", "public"]),
                "status": st.sampled_from(["confirmed", "edited", "removed"]),
                "support": st.sampled_from(
                    ["authored", "supported", "source_rejected", "source_deleted"]
                ),
            },
            optional={"evidence": st.just(SECRET), "user_id": st.just(SECRET)},
        ),
        max_size=12,
    ),
    other=junk,
)
def test_property_body_holds_only_public_eligible_rows_and_never_secrets(rows, other):
    full = [attr(**r) for r in rows]
    body = build_public_body(
        raw(attributes=full, cards=[other], interests=other, introduction=other)
    )
    ok = [r for r in rows if r["visibility"] == "public" and r["status"] != "removed"
          and r["support"] in ("authored", "supported")]  # fmt: skip
    assert len(body["attributes"]) == len(ok)
    assert SECRET not in json.dumps(body)
    assert set(body) == {"handle", "display_name", "introduction", "interests", "attributes",
                         "cards", "has_avatar", "published_at"}  # fmt: skip
