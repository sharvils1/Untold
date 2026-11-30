"""Social serializers (spec 10): named-field copies, so function output cannot leak extra keys."""

import json

from app.social import schemas, service

SECRET = "TOP-SECRET"


def test_person_copies_only_named_fields():
    raw = {"handle": "bea", "display_name": "Bea", "has_avatar": True, "user_id": SECRET,
           "email": SECRET, "storage_path": SECRET}  # fmt: skip
    assert service._person(raw) == {"handle": "bea", "display_name": "Bea", "has_avatar": True}
    assert service._person(None) is None
    assert service._person({"handle": "x"}) == {
        "handle": "x",
        "display_name": None,
        "has_avatar": False,
    }


def test_discover_item_model_drops_unknown_fields():
    item = schemas.DiscoverItem.model_validate(
        {
            "handle": "bea",
            "cards": [],
            "shared_attributes": [],
            "shared_interests": [],
            "reasons": ["Recently published"],
            "shared_count": 0,
            "following": False,
            "connection": {"state": "none"},
            "user_id": SECRET,
            "evidence": SECRET,
        }  # fmt: skip
    )
    assert SECRET not in json.dumps(item.model_dump(mode="json"))


def test_reasons_are_plain_words_and_default_honestly():
    assert service._reasons([], []) == ["Recently published"]
    out = service._reasons(
        [{"category": "interest", "label": "Folklore"}], [{"id": "music", "label": "Music"}]
    )
    assert out == ["You both: Folklore (interest)", "You both chose the interest Music"]


def test_unknown_function_codes_become_a_generic_500_without_detail():
    class E:
        class diag:  # noqa: N801
            message_primary = "something_internal: secret table name"
            message_detail = SECRET

    err = service._map(E())  # type: ignore[arg-type]
    assert err.status == 500 and SECRET not in err.message
