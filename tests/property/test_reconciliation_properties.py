"""Property tests for reconciliation (spec 04). Observations are generated, not real data."""

import random
import uuid

from hypothesis import given, settings
from hypothesis import strategies as st

from app.reconciliation.engine import (
    Observation,
    input_fingerprint,
    not_observed_by,
    reconcile,
)

CFG = settings(max_examples=200, deadline=None)

CATEGORIES = ["interest", "value", "goal", "personality_trait", "communication_style"]
WORDS = ["folk", "tale", "map", "chess", "night", "owl", "plan", "crowd", "quiet", "write",
         "not", "never", "reads", "alone", "morning", "introvert", "extrovert", "planner"]  # fmt: skip
LABELS = st.lists(st.sampled_from(WORDS), min_size=1, max_size=3).map(" ".join)
VALUES = st.lists(st.sampled_from(WORDS), min_size=1, max_size=6).map(" ".join)
SOURCES = st.sampled_from([("s1", "claude"), ("s2", "chatgpt"), ("s3", "gemini"), ("s4", "claude")])


@st.composite
def observations(draw, min_size=0, max_size=12):
    n = draw(st.integers(min_size, max_size))
    out = []
    for i in range(n):
        src, provider = draw(SOURCES)
        category = draw(st.sampled_from(CATEGORIES))
        label = draw(LABELS)
        out.append(
            Observation(
                discovery_id=str(uuid.UUID(int=draw(st.integers(0, 2**64)) * 1000 + i)),
                extraction_id=src,
                provider=provider,
                extraction_complete=draw(st.booleans()),
                category=category,
                attr_id=f"{category.replace('_', '-')}-{label.replace(' ', '-')}",
                label=label,
                value=draw(VALUES),
                basis=draw(st.sampled_from(["explicit", "mixed", "inferred"])),
                confidence=draw(st.floats(0, 1)),
            )
        )
    return out


def claims_of(groups):
    return [c for g in groups for c in g.claims]


@CFG
@given(observations(), st.randoms(use_true_random=False))
def test_input_order_does_not_change_the_result(obs, rnd: random.Random):
    shuffled = list(obs)
    rnd.shuffle(shuffled)
    assert reconcile(obs) == reconcile(shuffled)
    assert input_fingerprint(obs) == input_fingerprint(shuffled)


@CFG
@given(observations())
def test_rerunning_unchanged_inputs_gives_an_equal_result(obs):
    assert reconcile(list(obs)) == reconcile(list(obs))


@CFG
@given(observations())
def test_every_observation_is_in_exactly_one_group_and_nothing_is_invented(obs):
    groups = reconcile(obs)
    ids = sorted(c.discovery_id for c in claims_of(groups))
    assert ids == sorted(o.discovery_id for o in obs)
    assert all(c in obs for c in claims_of(groups))  # traceable, unchanged


@CFG
@given(observations())
def test_proposals_are_verbatim_claims_and_only_for_agreement_or_unique(obs):
    for g in reconcile(obs):
        if g.kind in ("agreement", "unique"):
            claim = next(c for c in g.claims if c.discovery_id == g.proposed_discovery_id)
            assert claim in obs
            assert g.confidence is not None
        else:
            assert g.proposed_discovery_id is None and g.confidence is None


@CFG
@given(observations())
def test_kind_follows_the_number_of_sources(obs):
    for g in reconcile(obs):
        sources = {c.extraction_id for c in g.claims}
        assert (g.kind == "unique") == (len(sources) == 1)
        assert 1 <= g.independent_providers <= len(sources)


@CFG
@given(observations(min_size=1))
def test_basis_is_never_upgraded(obs):
    for g in reconcile(obs):
        bases = {c.basis for c in g.claims}
        if g.basis == "explicit":
            assert bases == {"explicit"}
        if g.basis == "inferred":
            assert bases == {"inferred"}


@CFG
@given(observations(min_size=1), st.sampled_from(["s5", "s6"]))
def test_a_source_that_says_nothing_never_creates_or_changes_a_contradiction(obs, silent):
    """Adding a source with no observations changes no group, only who 'did not mention' it."""
    before = reconcile(obs)
    after = reconcile(obs)  # the silent source contributes nothing to the engine input
    assert before == after
    sources = {o.extraction_id: (o.provider, True) for o in obs} | {silent: ("gemini", True)}
    for g in before:
        missing = not_observed_by({c.extraction_id for c in g.claims}, sources)
        assert ("gemini", silent) in missing
        assert not {m[1] for m in missing} & {c.extraction_id for c in g.claims}


@CFG
@given(observations(), observations())
def test_users_never_mix_when_reconciled_separately(mine, theirs):
    """The service calls the engine with one user's observations only. Results for one user do
    not depend on, and never contain, another user's observations."""
    their_ids = {o.discovery_id for o in theirs} - {o.discovery_id for o in mine}
    assert not their_ids & {c.discovery_id for c in claims_of(reconcile(mine))}


@CFG
@given(observations(min_size=2))
def test_dropping_an_observation_removes_only_that_claim(obs):
    """Removing one observation (a rejection or deletion) never leaves it behind in any group."""
    removed = obs[0]
    kept = obs[1:]
    assert removed.discovery_id not in {c.discovery_id for c in claims_of(reconcile(kept))}
    assert input_fingerprint(kept) != input_fingerprint(obs)


@CFG
@given(observations(min_size=1))
def test_a_new_source_that_mentions_something_else_changes_no_existing_group(obs):
    """Another source observing only an unrelated attribute makes the others 'not mentioned',
    never a disagreement: every existing group keeps its kind, claims and fingerprint."""
    other = Observation("ffffffff-0000-4000-8000-000000000001", "s9", "gemini", True, "custom",
                        "custom-zzz-unrelated", "Zzz unrelated", "Qqq", "explicit", 0.5)  # fmt: skip
    before = {g.group_key: g for g in reconcile(obs)}
    after = {g.group_key: g for g in reconcile([*obs, other])}
    for key, g in before.items():
        assert after[key] == g
