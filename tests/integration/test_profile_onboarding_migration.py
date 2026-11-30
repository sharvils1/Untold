"""Migration 0002 on PostgreSQL with the Supabase shim (not real Supabase)."""

import uuid

import pytest
from dbutil import acting_as, apply_migration
from psycopg import errors

A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


@pytest.fixture
def two(db):
    for uid in (A, B):
        db.execute("insert into auth.users (id, email) values (%s, %s)", [uid, f"{uid}@x.test"])
    return db


def test_applies_repeatedly_and_keeps_data(two):
    two.execute(
        "update public.profiles set introduction='kept', interests='{music}' where user_id=%s", [A]
    )
    apply_migration(two, "0002_profile_onboarding.sql")
    assert two.execute(
        "select introduction, interests from public.profiles where user_id=%s", [A]
    ).fetchone() == ("kept", ["music"])


def test_new_columns_default_to_empty(two):
    assert two.execute(
        "select introduction, interests, onboarded_at from public.profiles where user_id=%s", [A]
    ).fetchone() == (None, [], None)


def test_owner_can_update_onboarding_fields_only_on_their_row(two):
    with acting_as(two, "authenticated", A):
        cur = two.execute(
            "update public.profiles set display_name='Ada', introduction='Hi', interests='{art,music}',"
            " onboarded_at=now()"
        )
        assert cur.rowcount == 1  # RLS limits an unfiltered update to the caller's row
    assert two.execute(
        "select introduction from public.profiles where user_id=%s", [B]
    ).fetchone() == (None,)


def test_user_cannot_read_another_users_onboarding_fields(two):
    two.execute("update public.profiles set introduction='secret' where user_id=%s", [B])
    with acting_as(two, "authenticated", A):
        assert (
            two.execute("select introduction from public.profiles where user_id=%s", [B]).fetchall()
            == []
        )


def test_anon_has_no_access_to_new_columns(two):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "anon"):
            two.execute("select introduction, interests from public.profiles")


@pytest.mark.parametrize("col", ["user_id", "created_at", "updated_at"])
def test_privileged_columns_remain_not_updatable(two, col):
    assert two.execute(
        "select has_column_privilege('authenticated','public.profiles',%s,'UPDATE')", [col]
    ).fetchone() == (False,)


@pytest.mark.parametrize(
    "assignment",
    [
        "introduction=''",
        "introduction=' padded '",
        "introduction=repeat('x',281)",
        "introduction=E'two\\nlines'",
        "introduction=E'rtl\\u202eoverride'",
        "interests=array['Music']",
        "interests=array['music','music']",
        "interests=array['a1','a2','a3','a4','a5','a6','a7','a8','a9','a10','a11','a12','a13']",
        "interests=array['music',null]",
        "interests=null",
    ],
)
def test_database_rejects_invalid_values(two, assignment):
    with pytest.raises((errors.CheckViolation, errors.NotNullViolation)):
        two.execute(f"update public.profiles set {assignment} where user_id=%s", [A])


def test_boundary_values_are_accepted(two):
    two.execute(
        "update public.profiles set introduction=repeat('x',280),"
        " interests=array['a1','a2','a3','a4','a5','a6','a7','a8','a9','a10','a11','a12']"
        " where user_id=%s",
        [A],
    )
