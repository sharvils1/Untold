"""Property: arbitrary onboarding input never produces a server error, and a stored profile always
satisfies the database rules."""

from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.profiles.interests import INTEREST_IDS, MAX_INTERESTS
from app.profiles.schemas import ProfileUpdate

CFG = settings(max_examples=200, deadline=None)
TEXT = st.text(max_size=400)


@CFG
@given(
    name=TEXT,
    intro=st.none() | TEXT,
    interests=st.lists(st.sampled_from(sorted(INTEREST_IDS) + ["x", "", "Music"]), max_size=20),
)
def test_update_validation_returns_a_value_or_a_validation_error(name, intro, interests):
    try:
        update = ProfileUpdate(display_name=name, introduction=intro, interests=interests)
    except ValidationError:
        return
    assert (
        1 <= len(update.display_name) <= 40 and update.display_name == update.display_name.strip()
    )
    assert update.introduction is None or 1 <= len(update.introduction) <= 280
    assert len(update.interests) <= MAX_INTERESTS
    assert len(update.interests) == len(set(update.interests))
    assert set(update.interests) <= INTEREST_IDS
