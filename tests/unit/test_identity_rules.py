"""Pure canonical identity rules (spec 05): promotion drafts, status, support, snapshots, public view."""

import json
import uuid

import pytest

from app.identity import snapshot
from app.identity.rules import (
    Claim,
    GroupInfo,
    derive_status,
    drafts_from_decision,
    support_state,
    value_key,
)
from app.identity.serializer import public_view

D1, D2, D3 = (uuid.UUID(int=i) for i in (1, 2, 3))


def claim(i, label="Chess", value="Plays chess.", basis="explicit", confidence=0.7):
    return Claim(uuid.UUID(int=i), label, value, basis, confidence)


def group(kind="agreement", members=None, confidence=0.9, basis="mixed"):
    members = members or (claim(1), claim(2, value="Plays chess nightly.", confidence=0.5))
    return GroupInfo("interest/chess", kind, "interest", basis, confidence, tuple(members))


def test_accept_on_agreement_uses_group_basis_confidence_and_supporting_links():
    (d,) = drafts_from_decision(group(), "accept", [D1], None, None)
    assert (d.attr_key, d.label, d.value) == ("interest/chess", "Chess", "Plays chess.")
    assert (d.basis, d.confidence) == ("mixed", 0.9)
    assert d.sources == ((D1, "chosen"), (D2, "supporting"))


def test_accept_on_a_contradiction_links_only_the_chosen_claim_with_its_own_numbers():
    g = group("contradiction", confidence=None, basis="explicit")
    (d,) = drafts_from_decision(g, "accept", [D2], None, None)
    assert d.sources == ((D2, "chosen"),)
    assert (d.value, d.confidence, d.basis) == ("Plays chess nightly.", 0.5, "explicit")


def test_keep_multiple_gives_one_attribute_per_claim_with_distinct_keys():
    g = group("variation", confidence=None)
    drafts = drafts_from_decision(g, "keep_multiple", [D1, D2], None, None)
    assert len(drafts) == 2 and len({d.attr_key for d in drafts}) == 2
    assert all(d.attr_key.startswith("interest/chess~") for d in drafts)
    assert [d.sources for d in drafts] == [((D1, "chosen"),), ((D2, "chosen"),)]


def test_keep_multiple_with_identical_wording_collapses_to_one():
    g = group("variation", members=(claim(1), claim(2)), confidence=None)
    assert len(drafts_from_decision(g, "keep_multiple", [D1, D2], None, None)) == 1


def test_edit_uses_the_users_wording_and_never_invents_confidence():
    g = group("contradiction", confidence=None)
    (d,) = drafts_from_decision(g, "edit", [], "Chess", "Plays when it is quiet.")
    assert (d.label, d.value) == ("Chess", "Plays when it is quiet.")
    assert d.confidence == 0.5  # the lowest member, never higher than any source
    assert d.sources == ((D1, "supporting"), (D2, "supporting"))
    (d,) = drafts_from_decision(group(), "edit", [], "Chess", "Mine.")
    assert d.confidence == 0.9


@pytest.mark.parametrize("action", ["reject", "defer", "nonsense"])
def test_other_actions_never_produce_drafts(action):
    with pytest.raises(ValueError):
        drafts_from_decision(group(), action, [], None, None)


def test_value_key_ignores_case_and_spacing():
    assert value_key("  Plays   CHESS ") == value_key("plays chess")
    assert value_key("plays chess") != value_key("plays go")


def test_status_follows_the_text():
    assert derive_status("a", "b", "a", "b") == "confirmed"
    assert derive_status("a", "c", "a", "b") == "edited"


@pytest.mark.parametrize(
    ("origin", "links", "expected"),
    [
        ("authored", [], "authored"),
        ("promoted", ["proposed"], "supported"),
        ("promoted", ["rejected", "confirmed"], "supported"),
        ("promoted", ["rejected"], "source_rejected"),
        ("promoted", ["rejected", None], "source_rejected"),
        ("promoted", [None, None], "source_deleted"),
        ("promoted", [], "source_deleted"),
    ],
)
def test_support_state(origin, links, expected):
    assert support_state(origin, links) == expected


def attrs():
    base = {"category": "interest", "label": "A", "value": "v", "basis": "explicit",
            "confidence": 0.7, "visibility": "private", "origin": "promoted", "status": "confirmed"}  # fmt: skip
    return [
        base | {"id": D1, "attr_key": "interest/b"},
        base | {"id": D2, "attr_key": "interest/a", "status": "edited", "confidence": None},
        base | {"id": D3, "attr_key": "interest/c", "status": "removed"},
    ]


def test_snapshot_skips_removed_sorts_and_has_only_allowed_keys():
    content = snapshot.build_content(attrs())
    assert [e["key"] for e in content["attributes"]] == ["interest/a", "interest/b"]
    assert all(set(e) == set(snapshot.ENTRY_KEYS) for e in content["attributes"])
    assert (
        content["attributes"][0]["edited"] is True
        and content["attributes"][0]["confidence"] is None
    )
    assert content["attributes"][1]["confidence"] == "0.700"
    assert set(content) == {"format", "attributes"}


def test_snapshot_hash_is_stable_and_order_independent():
    a = attrs()
    h1 = snapshot.content_hash(snapshot.build_content(a))
    h2 = snapshot.content_hash(snapshot.build_content(list(reversed(a))))
    assert h1 == h2 and len(h1) == 64
    assert snapshot.canonical_json(snapshot.build_content(a)) == snapshot.canonical_json(
        json.loads(snapshot.canonical_json(snapshot.build_content(a)))
    )
    changed = attrs()
    changed[0]["label"] = "Different"
    assert snapshot.content_hash(snapshot.build_content(changed)) != h1


def test_snapshot_hash_does_not_depend_on_extra_row_fields():
    a = attrs()
    noisy = [r | {"updated_at": "2026", "version": 9, "source_count": 4, "support": "x"} for r in a]
    assert snapshot.content_hash(snapshot.build_content(noisy)) == snapshot.content_hash(
        snapshot.build_content(a)
    )


def test_public_view_is_an_allowlist():
    row = {"id": D1, "category": "interest", "label": "A", "value": "v", "visibility": "public",
           "status": "confirmed", "support": "supported", "basis": "inferred", "evidence": "secret",
           "user_id": "u", "confidence": 0.3}  # fmt: skip
    (out,) = public_view([row])
    assert set(out) == {"id", "category", "label", "value"}
    assert public_view([row | {"visibility": "private"}]) == []
    assert public_view([row | {"visibility": "connections"}]) == []
    assert public_view([row | {"status": "removed"}]) == []
    assert public_view([row | {"support": "source_rejected"}]) == []
    assert public_view([row | {"support": "source_deleted"}]) == []
    assert len(public_view([row | {"support": "authored"}])) == 1
