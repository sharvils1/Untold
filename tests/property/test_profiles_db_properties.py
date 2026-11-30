"""Property tests that execute against the real database (see tests/dbutil.py)."""

import json
import uuid

import psycopg
from dbutil import acting_as
from hypothesis import given, settings
from hypothesis import strategies as st

CFG = settings(max_examples=200, deadline=None)
# PostgreSQL text and jsonb cannot contain NUL, so it is excluded.
TEXT = st.text(
    alphabet=st.characters(blacklist_characters="\x00", blacklist_categories=("Cs",)), max_size=80
)


@CFG
@given(TEXT)
def test_extracted_name_is_null_or_valid_for_any_text(shared_db, name):
    meta = json.dumps({"display_name": name})
    (result,) = shared_db.execute(
        "select public.profile_display_name_from_metadata(%s::jsonb)", [meta]
    ).fetchone()
    if result is not None:
        assert result == result.strip()
        assert 1 <= len(result) <= 40
        assert shared_db.execute(
            "select public.is_valid_display_name(%s)", [result]
        ).fetchone() == (True,)


@CFG
@given(TEXT)
def test_signup_never_fails_and_never_stores_an_invalid_name(shared_db, name):
    uid = uuid.uuid4()
    try:
        with shared_db.transaction():
            shared_db.execute(
                "insert into auth.users (id, email, raw_user_meta_data) values (%s, %s, %s::jsonb)",
                [uid, f"{uid}@example.com", json.dumps({"display_name": name})],
            )
            row = shared_db.execute(
                "select display_name from public.profiles where user_id=%s", [uid]
            ).fetchone()
            assert row is not None, "signup must always create a profile"
            stored = row[0]
            assert stored is None or (1 <= len(stored) <= 40 and stored == stored.strip())
            raise _Rollback
    except _Rollback:
        pass


@CFG
@given(
    st.recursive(
        st.none() | st.booleans() | st.integers() | st.text(max_size=10),
        lambda c: st.lists(c, max_size=3) | st.dictionaries(st.text(max_size=8), c, max_size=3),
        max_leaves=8,
    )
)
def test_signup_survives_arbitrary_metadata_shapes(shared_db, meta):
    uid = uuid.uuid4()
    try:
        with shared_db.transaction():
            try:
                payload = json.dumps(meta)
                if "\\u0000" in payload:
                    return
            except (TypeError, ValueError):
                return
            shared_db.execute(
                "insert into auth.users (id, email, raw_user_meta_data) values (%s, %s, %s::jsonb)",
                [uid, f"{uid}@example.com", payload],
            )
            assert shared_db.execute(
                "select count(*) from public.profiles where user_id=%s", [uid]
            ).fetchone() == (1,)
            raise _Rollback
    except _Rollback:
        pass


@CFG
@given(TEXT)
def test_owner_update_stores_a_value_only_if_the_database_accepts_it(shared_db, name):
    uid = uuid.uuid4()
    try:
        with shared_db.transaction():
            shared_db.execute(
                "insert into auth.users (id, email) values (%s, %s)", [uid, f"{uid}@example.com"]
            )
            try:
                with shared_db.transaction():  # savepoint
                    with acting_as(shared_db, "authenticated", uid) as c:
                        c.execute(
                            "update public.profiles set display_name=%s where user_id=%s",
                            [name, uid],
                        )
                accepted = True
            except psycopg.errors.CheckViolation:
                accepted = False
            (stored,) = shared_db.execute(
                "select display_name from public.profiles where user_id=%s", [uid]
            ).fetchone()
            assert (stored == name) if accepted else (stored is None)
            raise _Rollback
    except _Rollback:
        pass


class _Rollback(Exception):
    pass
