"""Card engine (spec 06): pure, so no database. Attributes here are TEST-AUTHORED."""

import json
import random
import uuid
from pathlib import Path

import pytest

from app.cards import engine
from app.cards.engine import ProposalError

REPO = Path(__file__).resolve().parents[2]


def attr(
    n,
    category="interest",
    label=None,
    value=None,
    basis="explicit",
    confidence=0.7,
    status="confirmed",
):
    return {
        "id": uuid.UUID(int=n), "category": category, "label": label or f"Label {n}",
        "value": value or f"Value number {n}.", "basis": basis,
        "confidence": None if basis == "user_stated" else confidence, "status": status,
    }  # fmt: skip


def sample():
    return [
        attr(1, "interest", "Folklore", "Likes reading folk tales."),
        attr(2, "interest", "Maps", "Collects old maps.", "inferred", 0.4),
        attr(3, "goal", "Write a novel", "Wants to finish a novel."),
        attr(4, "custom", "Night walks", "Walks at night to think.", "user_stated"),
        attr(5, "value", "Honesty", "Says things plainly.", "mixed", 0.6),
    ]


def test_below_the_minimum_there_are_no_concepts():
    assert engine.concepts([]) == []
    assert engine.concepts([attr(1)]) == []
    assert engine.concepts([attr(1), attr(2, status="removed")]) == []


def test_two_attributes_give_at_least_three_distinct_concepts():
    for pair in ([attr(1), attr(2)], [attr(1), attr(2, "goal")],
                 [attr(1, basis="user_stated"), attr(2, basis="user_stated")]):  # fmt: skip
        found = engine.concepts(pair)
        assert len(found) >= 3
        assert len({c.concept_key for c in found}) == len(found)


def test_concepts_are_dynamic_not_a_fixed_list():
    lenses = {c.lens for c in engine.concepts(sample())}
    assert {"signature", "category:interest", "spotlight"} <= lenses
    assert "category:goal" not in lenses  # one goal only: no theme card for it
    only_goals = {c.lens for c in engine.concepts([attr(1, "goal"), attr(2, "goal")])}
    assert "category:goal" in only_goals and "signature" not in only_goals


def test_removed_attributes_never_enter_a_concept():
    items = sample() + [attr(9, status="removed", label="Gone")]
    for c in engine.concepts(items):
        assert all(a["id"] != uuid.UUID(int=9) for a in c.attributes)


def test_order_of_input_does_not_change_anything():
    base = engine.concepts(sample())
    shuffled = sample()
    random.Random(4).shuffle(shuffled)
    other = engine.concepts(shuffled)
    assert [(c.concept_key, c.lens) for c in base] == [(c.concept_key, c.lens) for c in other]
    for a, b in zip(base, other, strict=True):
        assert engine.content_hash(engine.propose(a)) == engine.content_hash(engine.propose(b))


def test_same_input_gives_same_bytes_and_variants_differ():
    c = engine.concepts(sample())[0]
    assert engine.propose(c, 0) == engine.propose(c, 0)
    assert engine.content_hash(engine.propose(c, 0)) != engine.content_hash(engine.propose(c, 1))
    assert engine.propose(c, 0)["claims"][0] != engine.propose(c, 1)["claims"][0]


def test_every_proposal_is_valid_and_grounded():
    for variant in range(5):
        for c in engine.concepts(sample()):
            engine.validate_content(engine.propose(c, variant))


def test_title_and_description_come_from_the_claims_only():
    c = next(c for c in engine.concepts(sample()) if c.lens == "category:interest")
    content = engine.propose(c, 0)
    assert content["title"] == "Folklore & Maps"
    assert content["description"] == "Likes reading folk tales."  # the inferred value is left out
    assert [x["kind"] for x in content["claims"]] == ["observed", "inferred"]


def test_inferred_only_text_is_marked_inferred():
    content = engine.propose(engine.concepts([attr(1, basis="inferred"),
                                              attr(2, basis="inferred")])[0])  # fmt: skip
    assert content["description"].startswith("Inferred: ")
    assert all(c["kind"] == "inferred" for c in content["claims"])


def test_grounding_rejects_invented_text():
    content = engine.propose(engine.concepts(sample())[0])
    bad = {**content, "description": content["description"] + " Also loves skydiving."}
    with pytest.raises(ProposalError) as e:
        engine.validate_content(bad)
    assert e.value.code == "ungrounded"
    with pytest.raises(ProposalError):
        engine.validate_content({**content, "title": "A fearless adventurer"})
    # the same words are fine when the user wrote them
    engine.validate_content({**bad, "description_source": "user"})


def test_an_inference_cannot_be_passed_off_in_the_description():
    content = engine.propose(engine.concepts([attr(1), attr(2, basis="inferred")])[0])
    hijack = {**content, "description": content["description"] + " " + "Value number 2."}
    with pytest.raises(ProposalError):
        engine.validate_content(hijack)


def test_validation_rejects_unknown_shapes_and_vocabularies():
    content = engine.propose(engine.concepts(sample())[0])
    for bad in (
        {**content, "extra": 1},
        {**content, "claims": []},
        {**content, "art": {**content["art"], "palette": "neon"}},
        {**content, "claims": [{**content["claims"][0], "evidence": "x"}]},
        {**content, "title": "two\nlines", "title_source": "user"},
        {**content, "title": "", "title_source": "user"},
    ):
        with pytest.raises(ProposalError):
            engine.validate_content(bad)


def test_claims_carry_no_evidence_or_provider_keys():
    for c in engine.concepts(sample()):
        content = engine.propose(c)
        assert set(content) == set(engine.CONTENT_KEYS)
        assert all(set(x) == set(engine.CLAIM_KEYS) for x in content["claims"])
        assert set(content["art"]) == set(engine.ART_KEYS)


def test_maximum_lengths_are_respected():
    long = [
        attr(i, label="L" * 80, value=("word " * 80).strip(), confidence=0.5) for i in range(1, 9)
    ]
    for c in engine.concepts(long):
        content = engine.propose(c)
        assert len(content["title"]) <= 60 and len(content["description"]) <= 240
        engine.validate_content(content)


def test_compose_keeps_user_text_and_rederives_the_rest():
    c = engine.concepts(sample())[0]
    content = engine.propose(c)
    keep = {**content, "title": "My own title", "title_source": "user"}
    out = engine.compose(content["claims"][:2], c.lens, 0, c.concept_key, keep=keep)
    assert out["title"] == "My own title" and out["title_source"] == "user"
    assert out["description_source"] == "engine" and len(out["claims"]) == 2
    engine.validate_content(out)


def test_vocabulary_matches_the_renderer_contract():
    vocab = json.loads((REPO / "packages/card-renderer/vocabulary.json").read_text("utf-8"))
    assert tuple(vocab["palettes"]) == engine.PALETTES
    assert tuple(vocab["motifs"]) == engine.MOTIFS
    assert tuple(vocab["compositions"]) == engine.COMPOSITIONS
    assert tuple(vocab["claimKinds"]) == engine.CLAIM_KINDS
    assert set(vocab["formats"]) == {"portrait", "square", "story"}
