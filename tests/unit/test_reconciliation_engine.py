"""Reconciliation engine and text comparison on hand-built observations (spec 04 tasks 4.2, 4.3).
Observations here are TEST-AUTHORED, not real assistant output."""

import pytest

from app.reconciliation.compat import compatible, id_key, negation_pair, normalize
from app.reconciliation.engine import Observation, input_fingerprint, not_observed_by, reconcile
from app.reconciliation.opposites import side_of

_n = 0


def obs(src="s1", provider="claude", category="interest", attr_id="interest-folklore",
        label="Folklore", value="Likes folk tales.", basis="explicit", confidence=0.7,
        complete=True, did=None):  # fmt: skip
    global _n
    _n += 1
    return Observation(did or f"d{_n:04d}", src, provider, complete, category, attr_id, label,
                       value, basis, confidence)  # fmt: skip


def kinds(groups):
    return {g.group_key: g.kind for g in groups}


# ---- compatibility ---------------------------------------------------------------------------
def test_normalization_ignores_case_punctuation_stopwords_and_plurals():
    assert normalize("Likes the Folk-Tales!").tokens == normalize("likes folk tale").tokens


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("Likes reading folk tales", "likes folk tales", True),  # 3/4
        ("alpha beta gamma delta", "alpha beta gamma epsilon", True),  # 3/5 = 0.6, on the boundary
        ("alpha beta gamma", "alpha beta delta", False),  # 2/4 = 0.5
        ("one two three four five", "one two three zed yak", False),  # 3/7
        ("alpha beta", "alpha beta", True),
    ],
)
def test_threshold_boundary(a, b, expected):
    assert compatible(normalize(a), normalize(b)) is expected


def test_just_below_the_threshold_is_not_compatible():
    assert not compatible(normalize("aa bb cc dd ee"), normalize("aa bb cc xx yy zz"))  # 3/8


def test_negation_makes_values_incompatible_and_a_negation_pair():
    a, b = normalize("Enjoys large crowds"), normalize("Does not enjoy large crowds")
    assert not compatible(a, b)
    assert negation_pair(a, b)


def test_different_topics_with_different_polarity_are_not_a_negation_pair():
    assert not negation_pair(normalize("Enjoys crowds"), normalize("Never drinks coffee"))


def test_id_key_strips_category_prefix():
    assert id_key("communication_style", "communication-style-direct") == "direct"
    assert id_key("interest", "interest") == "interest"
    assert id_key("interest", "hobby-maps") == "hobby-maps"


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("Introvert", ("introversion", "a")),
        ("Extroverted", ("introversion", "b")),
        ("Night owl", ("chronotype", "b")),
        ("Morning person", ("chronotype", "a")),
        ("Not an introvert", None),
        ("Folklore", None),
        ("Introvert but spontaneous", None),  # two pairs: ambiguous, no side
    ],
)
def test_sides_of_opposite_pairs(label, expected):
    assert side_of(label) == expected


# ---- grouping and kinds ----------------------------------------------------------------------
def test_agreement_unique_and_missing_are_kept_apart():
    a1 = obs(
        "A", "claude", attr_id="interest-folklore", label="Folklore", value="Likes folk tales."
    )
    b1 = obs(
        "B", "chatgpt", attr_id="interest-folklore", label="Folk tales", value="Likes folk tales."
    )
    a2 = obs("A", "claude", attr_id="interest-maps", label="Maps", value="Collects old maps.")
    groups = reconcile([a1, b1, a2])
    by_key = {g.group_key: g for g in groups}
    assert by_key["interest/folklore"].kind == "agreement"
    assert by_key["interest/maps"].kind == "unique"
    sources = {"A": ("claude", True), "B": ("chatgpt", True)}
    assert not_observed_by({"A"}, sources) == [("chatgpt", "B")]
    assert by_key["interest/maps"].claims[0].discovery_id == a2.discovery_id


def test_differing_descriptions_are_a_variation_not_a_contradiction():
    groups = reconcile([
        obs("A", "claude", value="Likes folk tales."),
        obs("B", "chatgpt", value="Records oral histories in villages."),
    ])  # fmt: skip
    assert [g.kind for g in groups] == ["variation"]
    assert groups[0].proposed_discovery_id is None and groups[0].confidence is None


def test_negation_across_sources_is_a_contradiction():
    groups = reconcile([
        obs("A", "claude", category="personality_trait", attr_id="personality-trait-crowds",
            label="Crowds", value="Enjoys large crowds."),
        obs("B", "gemini", category="personality_trait", attr_id="personality-trait-crowds",
            label="Crowds", value="Does not enjoy large crowds."),
    ])  # fmt: skip
    assert [g.kind for g in groups] == ["contradiction"]
    assert groups[0].proposed_discovery_id is None


def test_opposite_labels_in_different_groups_are_united_across_sources():
    groups = reconcile([
        obs("A", "claude", category="personality_trait", attr_id="trait-introvert", label="Introvert", value="Recharges alone."),
        obs("B", "chatgpt", category="personality_trait", attr_id="trait-extrovert", label="Extrovert", value="Energised by people."),
    ])  # fmt: skip
    assert len(groups) == 1 and groups[0].kind == "contradiction"
    assert groups[0].pair_id == "introversion"
    assert groups[0].group_key == "personality_trait/pair:introversion"


def test_opposite_labels_from_one_source_are_not_a_cross_source_contradiction():
    groups = reconcile([
        obs("A", "claude", category="personality_trait", attr_id="trait-introvert", label="Introvert"),
        obs("A", "claude", category="personality_trait", attr_id="trait-extrovert", label="Extrovert"),
    ])  # fmt: skip
    assert sorted(kinds(groups).values()) == ["unique", "unique"]


def test_one_source_with_two_incompatible_values_is_unique_with_internal_difference():
    groups = reconcile([
        obs("A", "claude", value="Direct and brief."),
        obs("A", "claude", value="Careful and indirect.", did="zz"),
    ])  # fmt: skip
    assert groups[0].kind == "unique" and "internal_difference" in groups[0].ambiguity


def test_same_provider_twice_is_agreement_but_flagged_as_not_independent():
    groups = reconcile([obs("A", "claude"), obs("B", "claude")])
    assert groups[0].kind == "agreement"
    assert groups[0].independent_providers == 1
    assert "same_provider_only" in groups[0].ambiguity
    assert groups[0].confidence == 0.7  # no independence bonus


def test_agreement_confidence_adds_a_bonus_per_extra_provider_and_is_capped():
    g = reconcile([
        obs("A", "claude", confidence=0.9), obs("B", "chatgpt", confidence=0.9),
        obs("C", "gemini", confidence=0.9),
    ])[0]  # fmt: skip
    assert g.confidence == 1.0
    g = reconcile([obs("A", "claude", confidence=0.4), obs("B", "chatgpt", confidence=0.6)])[0]
    assert g.confidence == 0.6  # mean 0.5 + 0.1


def test_basis_is_never_upgraded_by_agreement():
    g = reconcile([obs("A", "claude", basis="inferred"), obs("B", "chatgpt", basis="inferred")])[0]
    assert g.basis == "inferred" and "inferred_only" in g.ambiguity
    g = reconcile([obs("A", "claude", basis="explicit"), obs("B", "chatgpt", basis="inferred")])[0]
    assert g.basis == "mixed"


def test_low_confidence_and_incomplete_source_are_reported_not_hidden():
    g = reconcile([obs("A", "claude", confidence=0.3, complete=False)])[0]
    assert set(g.ambiguity) == {"low_confidence", "incomplete_source"}
    assert g.proposed_discovery_id is not None  # still the claim's own value


def test_incomplete_sources_are_never_reported_as_not_observing():
    sources = {"A": ("claude", True), "B": ("gemini", False), "C": ("chatgpt", True)}
    assert not_observed_by({"A"}, sources) == [("chatgpt", "C")]


def test_proposal_is_one_claims_verbatim_text_chosen_by_confidence_then_basis():
    low = obs("A", "claude", label="Folklore", value="Likes folk tales.", confidence=0.6)
    high = obs("B", "chatgpt", label="Folk tales", value="Likes folk tales!", confidence=0.8)
    g = reconcile([low, high])[0]
    assert g.proposed_discovery_id == high.discovery_id


def test_categories_are_never_merged():
    groups = reconcile([
        obs("A", "claude", category="interest", attr_id="interest-chess", label="Chess"),
        obs("B", "chatgpt", category="goal", attr_id="goal-chess", label="Chess"),
    ])  # fmt: skip
    assert sorted(kinds(groups).values()) == ["unique", "unique"]


def test_fingerprint_ignores_order_and_changes_with_content():
    a, b = obs("A", "claude"), obs("B", "chatgpt")
    assert input_fingerprint([a, b]) == input_fingerprint([b, a])
    changed = Observation(**{**a.__dict__, "value": "Something else."})
    assert input_fingerprint([a, b]) != input_fingerprint([changed, b])


def test_empty_input_gives_no_groups():
    assert reconcile([]) == []
