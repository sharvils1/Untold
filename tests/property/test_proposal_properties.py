"""Property tests for AI proposal grounding (spec 07). Claims and "model output" are generated."""

import random
import uuid

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.cards import engine, grounding, proposals
from app.cards.engine import ProposalError


def attr(n, category, label, value, basis, confidence):
    return {
        "id": uuid.UUID(int=n), "category": category, "label": label, "value": value,
        "basis": basis, "confidence": None if basis == "user_stated" else confidence,
        "status": "confirmed",
    }  # fmt: skip


WORDS = ["lantern", "maps", "night", "walks", "folk", "tales", "novel", "plainly", "honest",
         "river", "garden", "chess", "never", "always", "very", "paris", "forty", "brave",
         "and", "the", "of", "with", "is"]  # fmt: skip
CFG = settings(max_examples=200, deadline=None, suppress_health_check=[HealthCheck.too_slow])


def sentence(draw_words):
    return " ".join(draw_words).capitalize() + "."


@st.composite
def scenario(draw):
    n = draw(st.integers(2, 6))
    attrs = []
    for i in range(n):
        label = " ".join(draw(st.lists(st.sampled_from(WORDS), min_size=1, max_size=3)))
        value = sentence(draw(st.lists(st.sampled_from(WORDS), min_size=2, max_size=8)))
        basis = draw(st.sampled_from(["user_stated", "explicit", "mixed", "inferred"]))
        attrs.append(attr(i + 1, "interest", label.capitalize(), value, basis, 0.5))
    claims = proposals.payload_for(attrs)[1]
    count = len(claims)
    statements = [
        {
            "text": sentence(draw(st.lists(st.sampled_from(WORDS), min_size=1, max_size=8))),
            "cites": draw(st.lists(st.sampled_from([f"c{i}" for i in range(1, count + 1)] + ["c99"]),
                                   min_size=1, max_size=3)),
        }
        for _ in range(draw(st.integers(1, 4)))
    ]  # fmt: skip
    raw = {
        "title": " ".join(draw(st.lists(st.sampled_from(WORDS), min_size=1, max_size=5))),
        "statements": statements,
        "palette": draw(st.sampled_from(engine.PALETTES)),
        "motif": draw(st.sampled_from(engine.MOTIFS)),
        "composition": draw(st.sampled_from(engine.COMPOSITIONS)),
    }
    return claims, raw


@CFG
@given(scenario())
def test_every_word_of_an_accepted_proposal_is_a_function_word_or_in_its_claims(case):
    claims, raw = case
    try:
        content = proposals.validate_proposal(raw, claims, "d" * 64)
    except ProposalError:
        return
    allowed = grounding.vocabulary(claims)
    for field in ("title", "description"):
        assert grounding.unsupported_words(content[field], allowed) == []
    by_alias = {f"c{i}": c for i, c in enumerate(claims, 1)}
    for s in raw["statements"]:
        cited = grounding.vocabulary(by_alias[c] for c in s["cites"])
        assert grounding.unsupported_words(s["text"], cited) == []
    assert content["claims"] == claims  # the model never changes the claims
    engine.validate_content(content)


@CFG
@given(scenario(), st.sampled_from(["never", "always", "very", "paris", "forty", "brave"]))
def test_an_added_unsupported_word_is_always_rejected(case, extra):
    claims, raw = case
    vocab = grounding.vocabulary(claims)
    if grounding.variants(extra) & vocab:
        return
    raw = {**raw, "statements": [dict(s) for s in raw["statements"]]}
    raw["statements"][0]["text"] = raw["statements"][0]["text"].rstrip(".") + f" {extra}."
    try:
        proposals.validate_proposal(raw, claims, "d" * 64)
    except ProposalError:
        return
    raise AssertionError("an unsupported word was accepted")


@CFG
@given(scenario())
def test_validation_is_deterministic(case):
    claims, raw = case
    results = []
    for _ in range(2):
        try:
            results.append(engine.content_hash(proposals.validate_proposal(raw, claims, "d" * 64)))
        except ProposalError as e:
            results.append(e.code)
    assert results[0] == results[1]
    _ = random
