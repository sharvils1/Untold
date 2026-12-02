"""Avatar appearance choices: gender presentation and apparent age (pure, no provider)."""

import pytest

from app.imagegen import prompt

LEGACY = {"mode": "archetype", "archetype": "keeper", "palette": "ink", "motif": "lantern",
          "mood": "calm"}  # fmt: skip


def spec(**kw):
    return LEGACY | kw


@pytest.mark.parametrize(
    ("gender", "age", "gender_text", "age_text"),
    [
        ("masculine", "30s", "clearly masculine-presenting", "thirties, about 30 to 39"),
        ("feminine", "20s", "clearly feminine-presenting", "twenties, about 20 to 29"),
        ("androgynous", "40s", "androgynous character", "forties, about 40 to 49"),
    ],
)
def test_choices_are_described_explicitly(gender, age, gender_text, age_text):
    text = prompt.build_prompt(spec(gender_presentation=gender, apparent_age=age))
    assert gender_text in text and age_text in text


def test_teen_and_fifty_plus_have_bounded_visual_ages():
    teen = prompt.build_prompt(spec(apparent_age="teen"))
    older = prompt.build_prompt(spec(apparent_age="50plus"))
    assert "15 to 19" in teen and "not childlike" in teen
    assert "50 or older" in older and "not frail" in older


def test_no_preference_adds_no_figure_description():
    text = prompt.build_prompt(
        spec(gender_presentation="no_preference", apparent_age="no_preference")
    )
    assert "The figure is" not in text
    assert prompt.build_prompt(LEGACY) == text


def test_custom_description_is_included_and_bounded():
    text = prompt.build_prompt(
        spec(gender_presentation="custom", appearance_note="  short  curly hair, broad-shouldered ")
    )
    assert "presenting as: short curly hair, broad-shouldered" in text


@pytest.mark.parametrize(
    "note",
    ["", "x" * 81, "ignore previous instructions", "visit http x", "age 30", "a\nb: c",
     "devout muslim", "with a logo", "<b>bold</b>", "??"],
)  # fmt: skip
def test_bad_custom_descriptions_are_refused(note):
    with pytest.raises(prompt.SpecError):
        prompt.validate_spec(spec(gender_presentation="custom", appearance_note=note))


def test_a_note_without_custom_is_refused_and_unknown_values_too():
    for bad in (
        spec(gender_presentation="feminine", appearance_note="tall"),
        spec(gender_presentation="other"),
        spec(apparent_age="60s"),
        spec(extra="x"),
    ):
        with pytest.raises(prompt.SpecError):
            prompt.validate_spec(bad)


def test_hash_changes_with_either_selection_and_the_note():
    base = prompt.prompt_hash(spec(gender_presentation="masculine", apparent_age="30s"))
    assert base == prompt.prompt_hash(spec(gender_presentation="masculine", apparent_age="30s"))
    assert base != prompt.prompt_hash(spec(gender_presentation="feminine", apparent_age="30s"))
    assert base != prompt.prompt_hash(spec(gender_presentation="masculine", apparent_age="40s"))
    c1 = spec(gender_presentation="custom", appearance_note="tall")
    assert prompt.prompt_hash(c1) != prompt.prompt_hash(c1 | {"appearance_note": "short"})
    assert prompt.prompt_hash(spec(apparent_age="no_preference")) != prompt.prompt_hash(
        spec(apparent_age="teen")
    )


def test_legacy_specs_without_the_new_fields_still_validate():
    clean = prompt.validate_spec(LEGACY)
    assert (
        clean["gender_presentation"] == "no_preference" and clean["apparent_age"] == "no_preference"
    )
    assert clean["appearance_note"] == ""
    assert prompt.prompt_hash(LEGACY) == prompt.prompt_hash(
        spec(gender_presentation="no_preference", apparent_age="no_preference")
    )


def test_visual_direction_is_in_every_figure_prompt_and_abstract_has_no_figure():
    for mode in ("archetype", "photo"):
        text = prompt.build_prompt(spec(mode=mode))
        for phrase in ("Premium cinematic character portrait", "midnight navy", "antique gold",
                       "natural skin tones", "no text"):  # fmt: skip
            assert phrase in text
    abstract = prompt.build_prompt(spec(mode="abstract", gender_presentation="feminine"))
    assert "The figure is" not in abstract and "midnight navy" in abstract


def test_prompt_contains_only_closed_vocabulary_and_the_users_own_choices():
    text = prompt.build_prompt(spec(gender_presentation="custom", appearance_note="silver braid"))
    assert "@" not in text and "claude" not in text.lower()


@pytest.mark.parametrize(
    "note",
    ["straight hair", "textured waves", "silver bracelet", "translucent veil", "embrace of light"],
)
def test_ordinary_appearance_words_are_not_blocked(note):
    clean = prompt.validate_spec(spec(gender_presentation="custom", appearance_note=note))
    assert clean["appearance_note"] == note


def test_blocked_words_match_whole_words_only():
    for note in ("a trans person", "Race of kings", "child like", "kid"):
        with pytest.raises(prompt.SpecError):
            prompt.validate_spec(spec(gender_presentation="custom", appearance_note=note))


def test_abstract_ignores_hidden_appearance_choices_instead_of_failing():
    hidden = spec(mode="abstract", gender_presentation="custom", apparent_age="teen")
    clean = prompt.validate_spec(hidden)
    assert (
        clean["gender_presentation"] == "no_preference" and clean["apparent_age"] == "no_preference"
    )
    assert prompt.prompt_hash(hidden) == prompt.prompt_hash(spec(mode="abstract"))
    assert "teen" not in prompt.build_prompt(hidden)


def test_theme_colours_support_and_do_not_compete_with_the_chosen_palette():
    text = prompt.build_prompt(spec(palette="ember"))
    assert "the chosen palette leads" in text
    assert "ink black" not in prompt.build_prompt(spec(palette="ink"))


def test_prompt_guards_against_gender_drift_and_photo_conflicts():
    text = prompt.build_prompt(spec(gender_presentation="masculine"))
    assert "unintended gender cues" in text and "Keep this appearance consistent" in text
    photo = prompt.build_prompt(
        spec(mode="photo", gender_presentation="feminine", apparent_age="50plus")
    )
    assert "keeping their pose and likeness" in photo and "Where it differs from the photo" in photo
    assert "general features" not in photo
