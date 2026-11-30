"""Migration 0001_profiles.sql executed against a real PostgreSQL with a Supabase-shaped auth schema."""

import json
import time
import uuid

import psycopg
import pytest
from dbutil import acting_as, apply_migration
from psycopg import errors

USER_A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
USER_B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def add_user(conn, uid, meta=None, email=None) -> None:
    conn.execute(
        "insert into auth.users (id, email, raw_user_meta_data) values (%s, %s, %s::jsonb)",
        [uid, email or f"{uid}@example.com", None if meta is None else json.dumps(meta)],
    )


def profile(conn, uid):
    return conn.execute(
        "select user_id, display_name, created_at, updated_at from public.profiles where user_id=%s",
        [uid],
    ).fetchone()


def count(conn, query: str, *params) -> int:
    return conn.execute(query, list(params)).fetchone()[0]


@pytest.fixture
def two_users(db):
    add_user(db, USER_A, {"display_name": "Ada"})
    add_user(db, USER_B, {"display_name": "Bob"})
    return db


# ---- fresh and repeated migration -----------------------------------------------------------
def test_fresh_migration_creates_expected_structure(blank_db):
    apply_migration(blank_db)
    cols = blank_db.execute(
        "select column_name, is_nullable from information_schema.columns "
        "where table_schema='public' and table_name='profiles' order by ordinal_position"
    ).fetchall()
    assert cols == [
        ("user_id", "NO"),
        ("display_name", "YES"),
        ("created_at", "NO"),
        ("updated_at", "NO"),
    ]
    pk = blank_db.execute(
        "select a.attname from pg_index i join pg_attribute a on a.attrelid=i.indrelid and a.attnum = any(i.indkey) "
        "where i.indrelid='public.profiles'::regclass and i.indisprimary"
    ).fetchall()
    assert pk == [("user_id",)]
    fk = blank_db.execute(
        "select confrelid::regclass::text, confdeltype from pg_constraint "
        "where conrelid='public.profiles'::regclass and contype='f'"
    ).fetchall()
    assert fk == [("auth.users", "c")]  # references auth.users, ON DELETE CASCADE
    assert blank_db.execute(
        "select relrowsecurity from pg_class where oid='public.profiles'::regclass"
    ).fetchone() == (True,)


def test_policies_are_exactly_select_own_and_update_own_for_authenticated(db):
    rows = db.execute(
        "select policyname, cmd, roles::text[] from pg_policies "
        "where schemaname='public' and tablename='profiles' order by policyname"
    ).fetchall()
    assert [(n, c, r) for n, c, r in rows] == [
        ("profiles_select_own", "SELECT", ["authenticated"]),
        ("profiles_update_own", "UPDATE", ["authenticated"]),
    ]


def test_privilege_matrix(db):
    def table_priv(role, priv):
        return db.execute(
            "select has_table_privilege(%s, 'public.profiles', %s)", [role, priv]
        ).fetchone()[0]

    def col_update(role, col):
        return db.execute(
            "select has_column_privilege(%s, 'public.profiles', %s, 'UPDATE')", [role, col]
        ).fetchone()[0]

    for priv in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        assert table_priv("anon", priv) is False
    assert table_priv("authenticated", "SELECT") is True
    for priv in ("INSERT", "DELETE"):
        assert table_priv("authenticated", priv) is False
    assert col_update("authenticated", "display_name") is True
    for col in ("user_id", "created_at", "updated_at"):
        assert col_update("authenticated", col) is False
    for priv in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        assert table_priv("service_role", priv) is True


def test_signup_function_is_not_callable_by_api_roles(db):
    for role in ("anon", "authenticated"):
        assert db.execute(
            "select has_function_privilege(%s, 'public.handle_new_user()', 'EXECUTE')", [role]
        ).fetchone() == (False,)


def test_signup_function_is_security_definer_with_locked_search_path(db):
    secdef, config = db.execute(
        "select prosecdef, proconfig from pg_proc where oid='public.handle_new_user()'::regprocedure"
    ).fetchone()
    assert secdef is True
    assert config == ['search_path=""']  # empty search_path: nothing resolves unqualified


def test_migration_can_be_applied_repeatedly(blank_db):
    for _ in range(3):
        apply_migration(blank_db)
    assert (
        count(
            blank_db,
            "select count(*) from pg_trigger where tgrelid='auth.users'::regclass and not tgisinternal",
        )
        == 1
    )
    assert (
        count(
            blank_db,
            "select count(*) from pg_trigger where tgrelid='public.profiles'::regclass and not tgisinternal",
        )
        == 1
    )
    assert count(blank_db, "select count(*) from pg_policies where tablename='profiles'") == 2


def test_rerun_preserves_data_and_user_edits(blank_db):
    apply_migration(blank_db)
    add_user(blank_db, USER_A, {"display_name": "Ada"})
    blank_db.execute("update public.profiles set display_name='Edited' where user_id=%s", [USER_A])
    before = profile(blank_db, USER_A)
    apply_migration(blank_db)
    assert profile(blank_db, USER_A) == before
    assert count(blank_db, "select count(*) from public.profiles") == 1


def test_users_existing_before_the_migration_are_backfilled(blank_db):
    add_user(blank_db, USER_A, {"display_name": "Early"})
    add_user(blank_db, USER_B, None)
    apply_migration(blank_db)
    assert profile(blank_db, USER_A)[1] == "Early"
    assert profile(blank_db, USER_B)[1] is None
    apply_migration(blank_db)
    assert count(blank_db, "select count(*) from public.profiles") == 2


# ---- signup trigger -------------------------------------------------------------------------
def test_signup_creates_profile(db):
    add_user(db, USER_A)
    uid, name, created, updated = profile(db, USER_A)
    assert uid == USER_A and name is None
    assert created is not None and updated is not None


@pytest.mark.parametrize(
    "meta, expected",
    [
        ({"display_name": "Ada"}, "Ada"),
        ({"display_name": "  Ada Lovelace  "}, "Ada Lovelace"),
        ({"display_name": "José 李雷 😀"}, "José 李雷 😀"),
        ({"display_name": "x" * 40}, "x" * 40),
        ({"display_name": "x" * 41}, None),
        ({"display_name": ""}, None),
        ({"display_name": "   "}, None),
        ({"display_name": "Ada\nLovelace"}, None),
        ({"display_name": "Ada\u200bL"}, None),  # zero-width space
        ({"display_name": "Ada\u202eL"}, None),  # right-to-left override
        ({"display_name": "Ada\u00a0L"}, None),  # no-break space
        ({"display_name": 5}, None),
        ({"display_name": True}, None),
        ({"display_name": None}, None),
        ({"display_name": ["Ada"]}, None),
        ({"display_name": {"a": 1}}, None),
        ({}, None),
        (None, None),
        ([], None),
        ("just a string", None),
    ],
)
def test_signup_applies_only_a_valid_display_name(db, meta, expected):
    add_user(db, USER_A, meta)  # signup must never fail on user-supplied metadata
    assert profile(db, USER_A)[1] == expected


def test_signup_ignores_unapproved_metadata_fields(db):
    hostile = {
        "user_id": str(USER_B),
        "created_at": "1999-01-01T00:00:00Z",
        "updated_at": "1999-01-01T00:00:00Z",
        "is_admin": True,
        "role": "service_role",
        "full_name": "Not Approved",
        "name": "Not Approved",
    }
    add_user(db, USER_A, hostile)
    uid, name, created, _ = profile(db, USER_A)
    assert uid == USER_A and name is None
    assert created.year >= 2025
    assert profile(db, USER_B) is None


def test_signup_ignores_app_metadata(db):
    db.execute(
        "insert into auth.users (id, email, raw_app_meta_data) values (%s, 'a@example.com', %s::jsonb)",
        [USER_A, json.dumps({"display_name": "FromAppMeta"})],
    )
    assert profile(db, USER_A)[1] is None


def test_duplicate_trigger_invocation_is_harmless(db):
    """A second trigger calling the same function makes it run twice per insert."""
    db.execute(
        "create trigger on_auth_user_created_again after insert on auth.users "
        "for each row execute function public.handle_new_user()"
    )
    add_user(db, USER_A, {"display_name": "Ada"})
    assert count(db, "select count(*) from public.profiles where user_id=%s", USER_A) == 1
    assert profile(db, USER_A)[1] == "Ada"


def test_replaying_the_trigger_function_never_overwrites_an_existing_profile(db):
    db.execute(
        "create trigger zz_replay after update on auth.users "
        "for each row execute function public.handle_new_user()"
    )
    add_user(db, USER_A, {"display_name": "FromMeta"})
    db.execute("update public.profiles set display_name='Kept' where user_id=%s", [USER_A])
    db.execute("update auth.users set email='new@example.com' where id=%s", [USER_A])  # replays
    assert profile(db, USER_A)[1] == "Kept"
    assert count(db, "select count(*) from public.profiles") == 1


def test_deleting_the_auth_user_deletes_the_profile(db):
    add_user(db, USER_A)
    db.execute("delete from auth.users where id=%s", [USER_A])
    assert profile(db, USER_A) is None


# ---- constraints ----------------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad",
    [
        "",
        " a",
        "a ",
        "x" * 41,
        "a\tb",
        "a\nb",
        "a\x1fb",
        "a\u200bb",
        "a\u202eb",
        "a\u00a0b",
        "a\u3000b",
        "a\ufeffb",
    ],
)
def test_invalid_display_names_are_rejected_by_the_database(db, bad):
    add_user(db, USER_A)
    with pytest.raises(errors.CheckViolation):
        db.execute("update public.profiles set display_name=%s where user_id=%s", [bad, USER_A])


@pytest.mark.parametrize(
    "good", ["A", "Ada Lovelace", "José", "李雷", "x" * 40, "a-b_c.d", "O'Brien"]
)
def test_valid_display_names_are_accepted(db, good):
    add_user(db, USER_A)
    db.execute("update public.profiles set display_name=%s where user_id=%s", [good, USER_A])
    assert profile(db, USER_A)[1] == good


def test_profile_requires_an_existing_auth_user(db):
    with pytest.raises(errors.ForeignKeyViolation):
        db.execute("insert into public.profiles (user_id) values (%s)", [USER_A])


# ---- RLS: owner access ----------------------------------------------------------------------
def test_owner_can_read_only_their_own_profile(two_users):
    with acting_as(two_users, "authenticated", USER_A) as c:
        rows = c.execute("select user_id, display_name from public.profiles").fetchall()
    assert rows == [(USER_A, "Ada")]


def test_owner_can_update_their_display_name_and_updated_at_advances(two_users):
    created, before = profile(two_users, USER_A)[2:]
    time.sleep(0.05)
    with acting_as(two_users, "authenticated", USER_A) as c:
        cur = c.execute(
            "update public.profiles set display_name='Ada L' where user_id=%s", [USER_A]
        )
        assert cur.rowcount == 1
    _, name, created_after, after = profile(two_users, USER_A)
    assert name == "Ada L"
    assert created_after == created
    assert after > before


def test_owner_can_clear_their_display_name(two_users):
    with acting_as(two_users, "authenticated", USER_A) as c:
        c.execute("update public.profiles set display_name=NULL where user_id=%s", [USER_A])
    assert profile(two_users, USER_A)[1] is None


def test_owner_cannot_set_an_invalid_display_name(two_users):
    with pytest.raises(errors.CheckViolation):
        with acting_as(two_users, "authenticated", USER_A) as c:
            c.execute(
                "update public.profiles set display_name=%s where user_id=%s", ["x" * 41, USER_A]
            )
    assert profile(two_users, USER_A)[1] == "Ada"


# ---- RLS: cross-user isolation --------------------------------------------------------------
def test_user_cannot_read_another_users_profile(two_users):
    with acting_as(two_users, "authenticated", USER_A) as c:
        assert (
            c.execute("select * from public.profiles where user_id=%s", [USER_B]).fetchall() == []
        )
        assert c.execute("select count(*) from public.profiles").fetchone() == (1,)


def test_user_cannot_modify_another_users_profile(two_users):
    before = profile(two_users, USER_B)
    with acting_as(two_users, "authenticated", USER_A) as c:
        cur = c.execute(
            "update public.profiles set display_name='Hacked' where user_id=%s", [USER_B]
        )
        assert cur.rowcount == 0  # RLS hides the row; nothing is updated
    assert profile(two_users, USER_B) == before


@pytest.mark.parametrize("where", ["", "where true", "where 1=1"])
def test_update_without_column_filters_only_touches_the_callers_row(two_users, where):
    """Such statements read no columns, so SELECT policies are not applied; the UPDATE policy must hold."""
    with acting_as(two_users, "authenticated", USER_A) as c:
        cur = c.execute(f"update public.profiles set display_name='Mass Edit' {where}")  # noqa: S608
        assert cur.rowcount == 1
    assert profile(two_users, USER_A)[1] == "Mass Edit"
    assert profile(two_users, USER_B)[1] == "Bob"


def test_user_cannot_take_over_a_profile_by_changing_ownership(two_users):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two_users, "authenticated", USER_A) as c:
            c.execute("update public.profiles set user_id=%s where user_id=%s", [USER_A, USER_B])
    assert profile(two_users, USER_B)[1] == "Bob"


def test_authenticated_without_a_subject_sees_nothing(two_users):
    with acting_as(two_users, "authenticated") as c:  # no JWT claims: auth.uid() is NULL
        assert c.execute("select count(*) from public.profiles").fetchone() == (0,)


def test_jwt_subject_for_a_user_without_profile_sees_nothing(two_users):
    with acting_as(two_users, "authenticated", uuid.uuid4()) as c:
        assert c.execute("select count(*) from public.profiles").fetchone() == (0,)


# ---- privileged fields ----------------------------------------------------------------------
@pytest.mark.parametrize(
    "col, value",
    [("user_id", str(USER_A)), ("created_at", "2000-01-01"), ("updated_at", "2000-01-01")],
)
def test_user_cannot_modify_privileged_columns(two_users, col, value):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two_users, "authenticated", USER_A) as c:
            c.execute(f"update public.profiles set {col}=%s where user_id=%s", [value, USER_A])  # noqa: S608


def test_user_cannot_insert_or_delete_profiles(two_users):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two_users, "authenticated", USER_A) as c:
            c.execute("insert into public.profiles (user_id) values (%s)", [uuid.uuid4()])
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two_users, "authenticated", USER_A) as c:
            c.execute("delete from public.profiles where user_id=%s", [USER_A])
    assert count(two_users, "select count(*) from public.profiles") == 2


def test_authenticated_cannot_read_auth_users(two_users):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two_users, "authenticated", USER_A) as c:
            c.execute("select * from auth.users")


# ---- the three layers that protect ownership, each proven on its own -------------------------
# Ownership of a profile is protected by (1) column privileges, (2) the BEFORE UPDATE trigger and
# (3) the update policy's WITH CHECK. Layers 1 and 2 hide layer 3 in normal operation (found by
# mutation testing in task 1.4). Each test below removes the other layers so it fails if that
# layer alone is weakened.
USER_C = uuid.UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


@pytest.fixture
def takeover_setup(two_users):
    """User C exists in auth.users but has no profile, so a row can be moved to C's id."""
    add_user(two_users, USER_C, {"display_name": "Cy"})
    two_users.execute("delete from public.profiles where user_id=%s", [USER_C])
    return two_users


def move_row(conn, target, *, with_where=False):
    """Try to move the caller's row to another owner id.

    Without a WHERE clause the statement reads no columns, so only the UPDATE policy applies. With a
    WHERE clause PostgreSQL also applies the SELECT policy to the new row (an extra layer), which
    would hide a weakened WITH CHECK.
    """
    where = " where user_id=%s" if with_where else ""
    params = [target, USER_A] if with_where else [target]
    with acting_as(conn, "authenticated", USER_A) as c:
        c.execute(f"update public.profiles set user_id=%s{where}", params)  # noqa: S608


def test_with_check_alone_blocks_ownership_transfer(takeover_setup):
    db = takeover_setup
    db.execute("grant update (user_id) on public.profiles to authenticated")  # layer 1 removed
    db.execute(
        "alter table public.profiles disable trigger profiles_before_update"
    )  # layer 2 removed
    with pytest.raises(errors.InsufficientPrivilege) as e:
        move_row(db, USER_C)
    assert "row-level security" in str(e.value)  # the WITH CHECK, not a column privilege
    assert profile(db, USER_A)[1] == "Ada" and profile(db, USER_C) is None


def test_with_check_alone_blocks_taking_over_an_existing_profile_id(takeover_setup):
    db = takeover_setup
    db.execute("grant update (user_id) on public.profiles to authenticated")
    db.execute("alter table public.profiles disable trigger profiles_before_update")
    with pytest.raises(errors.InsufficientPrivilege) as e:
        move_row(db, USER_B)
    assert "row-level security" in str(e.value)
    assert profile(db, USER_B)[1] == "Bob"


def test_with_check_still_allows_a_write_that_stays_in_scope(takeover_setup):
    """Control: the same setup accepts an in-scope write, so the tests above are not vacuous."""
    db = takeover_setup
    db.execute("grant update (user_id) on public.profiles to authenticated")
    db.execute("alter table public.profiles disable trigger profiles_before_update")
    move_row(db, USER_A)  # user_id unchanged: new row still belongs to the caller
    with acting_as(db, "authenticated", USER_A) as c:
        c.execute("update public.profiles set display_name='Still Mine' where user_id=%s", [USER_A])
    assert profile(db, USER_A)[1] == "Still Mine"


def test_select_policy_is_an_extra_layer_when_the_update_reads_columns(takeover_setup):
    """With the UPDATE policy's WITH CHECK removed, a filtered UPDATE is still blocked by the SELECT
    policy applied to the new row. This is why the WITH CHECK tests use an unfiltered UPDATE."""
    db = takeover_setup
    db.execute("grant update (user_id) on public.profiles to authenticated")
    db.execute("alter table public.profiles disable trigger profiles_before_update")
    db.execute("alter policy profiles_update_own on public.profiles with check (true)")
    with pytest.raises(errors.InsufficientPrivilege) as e:
        move_row(db, USER_C, with_where=True)
    assert "row-level security" in str(e.value)
    assert profile(db, USER_A)[1] == "Ada"


def test_update_policy_with_check_open_and_no_other_layer_would_allow_takeover(takeover_setup):
    """Documents the stakes: with every other layer removed, an unfiltered UPDATE does move the row."""
    db = takeover_setup
    db.execute("grant update (user_id) on public.profiles to authenticated")
    db.execute("alter table public.profiles disable trigger profiles_before_update")
    db.execute("alter policy profiles_update_own on public.profiles with check (true)")
    move_row(db, USER_C)  # only the (removed) WITH CHECK would have stopped this
    assert profile(db, USER_A) is None and profile(db, USER_C)[1] == "Ada"


def test_trigger_alone_blocks_ownership_transfer(takeover_setup):
    db = takeover_setup
    db.execute("grant update (user_id) on public.profiles to authenticated")  # layer 1 removed
    db.execute("alter policy profiles_update_own on public.profiles with check (true)")  # layer 3
    with pytest.raises(errors.CheckViolation) as e:
        move_row(db, USER_C)
    assert "immutable" in str(e.value)
    assert profile(db, USER_A)[1] == "Ada"


def test_column_privileges_alone_block_ownership_transfer(takeover_setup):
    db = takeover_setup
    db.execute("alter policy profiles_update_own on public.profiles with check (true)")  # layer 3
    db.execute("alter table public.profiles disable trigger profiles_before_update")  # layer 2
    with pytest.raises(errors.InsufficientPrivilege) as e:
        move_row(db, USER_C)
    assert "permission denied" in str(e.value)
    assert profile(db, USER_A)[1] == "Ada"


def test_without_a_policy_inserts_and_deletes_are_denied_even_if_privileges_are_granted(
    takeover_setup,
):
    """No insert or delete policy exists, so row-level security denies them by default."""
    db = takeover_setup
    db.execute(
        "grant insert, delete on public.profiles to authenticated"
    )  # privilege layer removed
    with pytest.raises(errors.InsufficientPrivilege) as e:
        with acting_as(db, "authenticated", USER_A) as c:
            c.execute(
                "insert into public.profiles (user_id, display_name) values (%s, 'Forged')",
                [USER_C],
            )
    assert "row-level security" in str(e.value)
    with acting_as(db, "authenticated", USER_A) as c:
        cur = c.execute("delete from public.profiles where user_id in (%s, %s)", [USER_A, USER_B])
        assert cur.rowcount == 0
    assert profile(db, USER_A) is not None and profile(db, USER_B) is not None


# ---- anonymous access -----------------------------------------------------------------------
@pytest.mark.parametrize(
    "statement",
    [
        "select * from public.profiles",
        "select count(*) from public.profiles",
        "update public.profiles set display_name='x'",
        "insert into public.profiles (user_id) values (gen_random_uuid())",
        "delete from public.profiles",
    ],
)
def test_anonymous_access_is_denied(two_users, statement):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two_users, "anon") as c:
            c.execute(statement)


def test_anonymous_with_a_forged_subject_claim_is_still_denied(two_users):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two_users, "anon", USER_A) as c:
            c.execute("select * from public.profiles")


# ---- service role is separate ---------------------------------------------------------------
def test_service_role_can_read_and_update_all_profiles(two_users):
    with acting_as(two_users, "service_role") as c:
        assert c.execute("select count(*) from public.profiles").fetchone() == (2,)
        c.execute(
            "update public.profiles set display_name='Support Fix' where user_id=%s", [USER_B]
        )
    assert profile(two_users, USER_B)[1] == "Support Fix"


@pytest.mark.parametrize("col, value", [("user_id", str(USER_A)), ("created_at", "2000-01-01")])
def test_ownership_and_creation_time_are_immutable_even_for_service_role(two_users, col, value):
    with pytest.raises(psycopg.Error) as e:
        with acting_as(two_users, "service_role") as c:
            c.execute(f"update public.profiles set {col}=%s where user_id=%s", [value, USER_B])  # noqa: S608
    assert "immutable" in str(e.value)


def test_service_role_cannot_bypass_the_display_name_constraint(two_users):
    with pytest.raises(errors.CheckViolation):
        with acting_as(two_users, "service_role") as c:
            c.execute("update public.profiles set display_name='' where user_id=%s", [USER_B])
