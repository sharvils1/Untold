"""Card engine properties (spec 06): random identities, no database."""

import uuid

from hypothesis import given, settings
from hypothesis import strategies as st

from app.cards import engine

CFG = settings(max_examples=200, deadline=None)
WORDS = st.text(alphabet="abcdefghijklmnop ", min_size=1, max_size=60).map(str.strip).filter(bool)
CATS = list(engine.CATEGORY_ART)


@st.composite
def identities(draw):
    n = draw(st.integers(0, 14))
    return [
        {
            "id": uuid.UUID(int=i + 1), "category": draw(st.sampled_from(CATS)),
            "label": draw(WORDS)[:80], "value": draw(WORDS) + draw(WORDS),
            "basis": (b := draw(st.sampled_from(["explicit", "mixed", "inferred", "user_stated"]))),
            "confidence": None if b == "user_stated" else draw(st.floats(0.05, 1)),
            "status": draw(st.sampled_from(["confirmed", "edited", "removed"])),
        }
        for i in range(n)
    ]  # fmt: skip


@CFG
@given(identities(), st.integers(0, 12))
def test_every_engine_proposal_is_valid_and_traces_to_active_attributes(items, variant):
    active = {str(a["id"]): a for a in items if a["status"] != "removed"}
    found = engine.concepts(items)
    assert (len(found) >= 3) == (len(active) >= 2)
    assert len({c.concept_key for c in found}) == len(found)
    for c in found:
        content = engine.propose(c, variant)
        engine.validate_content(content)
        for claim in content["claims"]:
            source = active[claim["attribute_id"]]  # traces to an active attribute
            assert (claim["label"], claim["value"]) == (source["label"], source["value"])
        # every word on the card is a claim word, a separator or a fixed marker
        allowed = {w for c2 in content["claims"] for w in (c2["label"] + " " + c2["value"]).split()}
        fixed = {"&", "·", "+", "more", "Inferred:", "…"}
        for word in (content["title"] + " " + content["description"]).split():
            assert (
                word in allowed
                or word in fixed
                or word.isdigit()
                or (word.endswith("\u2026") and word.rstrip("\u2026").isdigit())  # cut inside "+ N more"
                or any(a.startswith(word.rstrip("…")) for a in allowed)
                or (word.endswith("…") and "more".startswith(word.rstrip("…")))  # cut inside "more"
            ), word


@CFG
@given(identities(), st.integers(0, 5), st.randoms(use_true_random=False))
def test_order_independence_and_determinism(items, variant, rnd):
    shuffled = list(items)
    rnd.shuffle(shuffled)
    a = [(c.concept_key, engine.content_hash(engine.propose(c, variant)))
         for c in engine.concepts(items)]  # fmt: skip
    b = [(c.concept_key, engine.content_hash(engine.propose(c, variant)))
         for c in engine.concepts(shuffled)]  # fmt: skip
    assert a == b


@CFG
@given(identities())
def test_inferred_claims_are_always_labelled_inferred(items):
    by_id = {str(a["id"]): a for a in items}
    for c in engine.concepts(items):
        for claim in engine.propose(c)["claims"]:
            expected = by_id[claim["attribute_id"]]["basis"] == "inferred"
            assert (claim["kind"] == "inferred") == expected
