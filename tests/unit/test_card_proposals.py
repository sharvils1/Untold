"""Validation of model-written card proposals (spec 07). Pure. Claims here are TEST-AUTHORED and
the "model output" is hand-written test data, not output of a real model."""

import copy
import json

import pytest
from test_cards_engine import attr  # noqa: I001

from app.cards import engine, grounding, proposals
from app.cards.engine import ProposalError

CONCEPT = "c" * 64


@pytest.fixture
def claims():
    attrs = [
        attr(1, "interest", "Folklore", "Likes reading folk tales."),
        attr(2, "interest", "Maps", "Collects old maps.", "inferred", 0.4),
        attr(3, "goal", "Write a novel", "Wants to finish a novel."),
    ]
    return proposals.payload_for(attrs)[1]


def good(**over):
    base = {
        "title": "Folklore and maps",
        "statements": [
            {"text": "Likes reading folk tales.", "cites": ["c1"]},
            {"text": "Collects old maps.", "cites": ["c3"]},
        ],
        "palette": "ink",
        "motif": "lantern",
        "composition": "framed",
    }
    return base | over


def check(raw, claims):
    return proposals.validate_proposal(raw, claims, CONCEPT)


def reject(raw, claims, code):
    with pytest.raises(ProposalError) as e:
        check(raw, claims)
    assert e.value.code == code


def aliases(claims):
    return {c["attribute_id"]: f"c{i}" for i, c in enumerate(claims, 1)}


def test_a_grounded_proposal_becomes_valid_card_content(claims):
    content = check(good(), claims)
    engine.validate_content(content)
    assert content["title_source"] == content["description_source"] == "ai"
    assert content["art"]["source"] == "ai" and content["lens"] == "selection"
    assert [c["attribute_id"] for c in content["claims"]] == [c["attribute_id"] for c in claims]


def test_inferred_claims_keep_kind_confidence_and_get_marked(claims):
    content = check(good(), claims)
    inferred = next(c for c in content["claims"] if c["label"] == "Maps")
    assert inferred["kind"] == "inferred" and inferred["confidence"] == "0.400"
    assert content["description"] == "Likes reading folk tales. Inferred: Collects old maps."


def test_model_cannot_change_claims(claims):
    raw = good() | {"claims": [{"label": "Invented"}]}
    reject(raw, claims, "invalid_shape")


def test_a_description_with_only_inferred_claims_starts_with_the_marker():
    only = proposals.payload_for([attr(2, "interest", "Maps", "Collects old maps.", "inferred", 0.4),
                                  attr(3, "goal", "Moon", "Studies the moon.", "inferred", 0.4)])[1]  # fmt: skip
    raw = good(title="Maps", statements=[{"text": "Collects old maps.", "cites": ["c1"]}],
               composition="centered")  # fmt: skip
    assert check(raw, only)["description"].startswith("Inferred:")


@pytest.mark.parametrize(
    "text",
    [
        "Likes reading folk tales in Paris.",  # new place
        "Likes reading 40 folk tales.",  # new number
        "Never likes reading folk tales.",  # negation
        "Always likes reading folk tales.",  # intensifier
        "Is a brave reader of folk tales.",  # new trait
        "Likes reading folk tales with Anna.",  # new name
        "Loves reading folk tales.",  # different verb
    ],
)
def test_unsupported_statements_are_rejected(claims, text):
    reject(good(statements=[{"text": text, "cites": ["c1"]}]), claims, "unsupported_claim")


def test_a_statement_may_use_only_the_claims_it_cites(claims):
    # "maps" is in c3, not c1.
    reject(good(statements=[{"text": "Collects old maps.", "cites": ["c1"]}]), claims,
           "unsupported_claim")  # fmt: skip


def test_title_must_be_grounded_in_the_claims(claims):
    reject(good(title="Brave explorer of folklore"), claims, "unsupported_claim")


def test_light_plural_folding_is_allowed(claims):
    assert check(good(statements=[{"text": "Folk tale reading.", "cites": ["c1"]}]), claims)


@pytest.mark.parametrize("cites", [[], ["c9"], ["attribute-id"], [1], "c1"])
def test_citations_must_exist(claims, cites):
    reject(good(statements=[{"text": "Collects old maps.", "cites": cites}]), claims,
           "unknown_citation")  # fmt: skip


@pytest.mark.parametrize(
    "raw",
    [
        None, [], "text", {}, {"title": "x"},
        good() | {"extra": 1},
        good(statements=[]),
        good(statements=[{"text": "a", "cites": ["c1"]}] * 5),
        good(statements=["Collects old maps."]),
        good(statements=[{"text": "Collects old maps.", "cites": ["c2"], "x": 1}]),
        good(title=7),
        good(palette="neon"),
        good(motif="skull"),
        good(composition="spiral"),
    ],
)  # fmt: skip
def test_bad_shapes_are_rejected(claims, raw):
    with pytest.raises(ProposalError):
        check(raw, claims)


def test_composition_must_fit_the_claim_count(claims):
    assert check(good(composition="centered"), claims)  # centered fits up to 3 claims
    one = claims[:1]
    reject(good(title="Folklore", composition="ledger", statements=[{"text": "Folk tales.", "cites": ["c1"]}]), one,
           "invalid_shape")  # fmt: skip


def test_text_limits_and_hygiene(claims):
    reject(good(title="Folklore " * 10), claims, "unsafe_text")
    reject(good(title="Folklore\nand maps"), claims, "unsafe_text")
    long = " ".join(["Likes reading folk tales."] * 10)
    reject(good(statements=[{"text": long, "cites": ["c1"]}]), claims, "unsafe_text")
    hundred = " ".join(["Likes reading folk tales."] * 4)
    parts = [{"text": hundred, "cites": ["c1"]}] * 4
    reject(good(statements=parts), claims, "too_long")


def test_sensitive_and_credential_text_is_rejected():
    sensitive = proposals.payload_for([attr(1, "interest", "Church", "Goes to church."),
                                       attr(2, "interest", "Maps", "Collects maps.")])[1]  # fmt: skip
    reject(good(title="Church", statements=[{"text": "Goes to church.", "cites": ["c1"]}]),
           sensitive, "unsafe_text")  # fmt: skip
    secret = proposals.payload_for([attr(1, "interest", "Key", "sk-abcdefghijklmnopqrstuvwx"),
                                    attr(2, "interest", "Maps", "Collects maps.")])[1]  # fmt: skip
    reject(good(title="Key", statements=[{"text": "sk-abcdefghijklmnopqrstuvwx", "cites": ["c1"]}]),
           secret, "unsafe_text")  # fmt: skip


def test_validate_all_keeps_valid_drops_invalid_and_deduplicates(claims):
    raw = {"proposals": [good(), good(), good(title="Brave maps"), "junk", good(palette="rust")]}
    kept, rejected = proposals.validate_all(raw, claims, CONCEPT)
    assert len(kept) == 2
    assert sorted(rejected) == ["duplicate", "invalid_shape", "unsupported_claim"]


def test_validate_all_caps_at_three(claims):
    palettes = ["ink", "rust", "tide", "bone", "violet"]
    raw = {"proposals": [good(palette=p) for p in palettes]}
    kept, rejected = proposals.validate_all(raw, claims, CONCEPT)
    assert len(kept) == 3 and rejected == ["too_many", "too_many"]
    assert proposals.validate_all("x", claims, CONCEPT) == ([], ["invalid_shape"])


def test_stored_ai_text_is_rechecked_on_every_write(claims):
    content = check(good(), claims)
    tampered = copy.deepcopy(content)
    tampered["description"] = "Likes reading folk tales in Paris."
    with pytest.raises(ProposalError) as e:
        engine.validate_content(tampered)
    assert e.value.code == "ungrounded"
    tampered = copy.deepcopy(content)
    tampered["title"] = "Brave"
    with pytest.raises(ProposalError):
        engine.validate_content(tampered)


def test_payload_has_only_the_claim_words_and_no_ids_or_evidence():
    attrs = [attr(1, "interest", "Folklore", "Likes reading folk tales."),
             attr(2, "goal", "Maps", "Collects old maps.", "inferred", 0.4)]  # fmt: skip
    payload, claims = proposals.payload_for(attrs)
    blob = json.dumps(payload)
    for a in attrs:
        assert str(a["id"]) not in blob
    assert set(payload) == {"instruction_version", "claims"}
    assert all(
        set(c) == {"alias", "label", "value", "kind", "confidence"} for c in payload["claims"]
    )
    assert "interest" not in blob and "goal" not in blob
    assert [c["alias"] for c in payload["claims"]] == ["c1", "c2"] and len(claims) == 2


def test_payload_hash_changes_with_any_claim_word():
    base = [
        attr(1, "interest", "Folklore", "Likes reading folk tales."),
        attr(2, "goal", "Maps", "x"),
    ]
    other = [
        attr(1, "interest", "Folklore", "Likes reading folk tales!"),
        attr(2, "goal", "Maps", "x"),
    ]
    h1 = proposals.payload_hash(proposals.payload_for(base)[0])
    h2 = proposals.payload_hash(proposals.payload_for(other)[0])
    assert h1 != h2 and h1 == proposals.payload_hash(proposals.payload_for(base)[0])


def test_schema_is_strict_and_lists_the_aliases():
    schema = proposals.response_schema(["c1", "c2"])
    item = schema["properties"]["proposals"]["items"]
    assert item["additionalProperties"] is False and set(item["required"]) == set(
        item["properties"]
    )
    cites = item["properties"]["statements"]["items"]["properties"]["cites"]["items"]["enum"]
    assert cites == ["c1", "c2"]


def test_grounding_primitives():
    allowed = grounding.vocabulary([{"label": "Maps", "value": "Collects old maps."}])
    assert grounding.unsupported_words("Collects an old map", allowed) == []
    assert grounding.unsupported_words("Collects not old maps", allowed) == ["not"]
    assert grounding.unsupported_words("Inferred: collects old maps", allowed) == []
    assert grounding.unsupported_words("Collects 3 maps", allowed) == ["3"]
