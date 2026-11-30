"""Properties of the request-scoped database session, on real PostgreSQL (Supabase shim)."""

import json

from apiutil import PROPERTY_USERS
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from app.auth.verifier import AuthUser

CFG = settings(max_examples=100, deadline=None)
USERS = list(PROPERTY_USERS)
# PostgreSQL text cannot contain NUL; lone surrogates are not valid text.
EMAIL = st.none() | st.text(
    alphabet=st.characters(blacklist_characters="\x00", blacklist_categories=("Cs",)), max_size=100
)
NAME = st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=20)
SAFE_TEXT = st.text(
    alphabet=st.characters(blacklist_characters="\x00", blacklist_categories=("Cs",)), max_size=30
)


class Boom(Exception):
    pass


def assert_pool_connection_is_clean(database):
    with database.pool.connection() as conn:
        current, session, claims, timeout = conn.execute(
            "select current_user, session_user, current_setting('request.jwt.claims', true),"
            " current_setting('statement_timeout')"
        ).fetchone()
    assert current == session == "app_login"
    assert claims in (None, "")
    assert timeout == "0"


@CFG
@given(st.lists(st.tuples(st.integers(0, 2), EMAIL), min_size=1, max_size=8))
def test_any_sequence_of_users_on_one_pooled_connection_never_sees_another_identity(
    shared_database, steps
):
    for index, email in steps:
        uid = USERS[index]
        with shared_database.session(AuthUser(uid, email)) as conn:
            db_uid, claims_json, role, names = conn.execute(
                "select auth.uid()::text, current_setting('request.jwt.claims'), current_user,"
                " (select array_agg(user_id::text) from public.profiles)"
            ).fetchone()
            claims = json.loads(claims_json)
            assert db_uid == claims["sub"] == str(uid)
            assert role == "authenticated" and claims["role"] == "authenticated"
            assert claims.get("email") == (email or None)  # carried verbatim, as data only
            assert names == [str(uid)]  # RLS: exactly this caller's row, nobody else's
        assert_pool_connection_is_clean(shared_database)


@CFG
@given(st.integers(0, 2), NAME, st.booleans())
def test_a_session_commits_on_success_and_rolls_back_on_any_error(
    shared_db, shared_database, index, name, fail
):
    uid = USERS[index]
    (before,) = shared_db.execute(
        "select display_name from public.profiles where user_id=%s", [uid]
    ).fetchone()
    try:
        with shared_database.session(AuthUser(uid)) as conn:
            conn.execute(
                "update public.profiles set display_name=%s where user_id = auth.uid()", [name]
            )
            if fail:
                raise Boom
    except Boom:
        assert fail
    (after,) = shared_db.execute(
        "select display_name from public.profiles where user_id=%s", [uid]
    ).fetchone()
    assert after == (before if fail else name)
    assert_pool_connection_is_clean(shared_database)
    # restore a known value for later examples
    shared_db.execute(
        "update public.profiles set display_name=%s where user_id=%s", [PROPERTY_USERS[uid], uid]
    )


@CFG
@given(st.integers(0, 2), st.integers(0, 2), SAFE_TEXT)
def test_a_user_can_never_change_another_users_row(shared_db, shared_database, a, b, text):
    assume(a != b)  # same user is not an intrusion
    owner, intruder = USERS[a], USERS[b]
    (before,) = shared_db.execute(
        "select display_name from public.profiles where user_id=%s", [owner]
    ).fetchone()
    with shared_database.session(AuthUser(intruder)) as conn:
        cur = conn.execute(
            "update public.profiles set display_name=%s where user_id=%s", [text or "x", owner]
        )
        assert cur.rowcount == 0
    (after,) = shared_db.execute(
        "select display_name from public.profiles where user_id=%s", [owner]
    ).fetchone()
    assert after == before
