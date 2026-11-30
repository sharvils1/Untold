"""Migration 0007 on PostgreSQL with the Supabase shim (not real Supabase)."""

import hashlib
import uuid

import pytest
from dbutil import acting_as, apply_migration
from psycopg import errors
from test_extraction_migrations import discovery, request, submission

A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def fp(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


@pytest.fixture
def two(db):
    for uid in (A, B):
        db.execute("insert into auth.users (id, email) values (%s, %s)", [uid, f"{uid}@x.test"])
    return db


def make_run(conn, uid, version=1):
    return conn.execute(
        "insert into public.reconciliation_runs (user_id, version, algorithm_version,"
        " input_fingerprint, source_count, observation_count) values (%s, %s, '1', %s, 1, 1)"
        " returning id",
        [uid, version, fp(f"{uid}{version}")],
    ).fetchone()[0]


def make_group(conn, uid, run, discovery_ids, key="interest/x", kind="unique", position=0):
    proposed = discovery_ids[0] if kind in ("agreement", "unique") else None
    gid = conn.execute(
        "insert into public.reconciliation_groups (run_id, user_id, position, group_key, kind,"
        " category, basis, independent_providers, proposed_discovery_id, group_fingerprint)"
        " values (%s, %s, %s, %s, %s, 'interest', 'explicit', 1, %s, %s) returning id",
        [run, uid, position, key, kind, proposed, fp(key)],
    ).fetchone()[0]
    for i, d in enumerate(discovery_ids):
        conn.execute(
            "insert into public.reconciliation_members (group_id, user_id, discovery_id, position)"
            " values (%s, %s, %s, %s)",
            [gid, uid, d, i],
        )
    return gid


def decision(
    conn, uid, run, members, action="defer", chosen=(), label=None, value=None, key="interest/x"
):
    return conn.execute(
        "insert into public.reconciliation_decisions (user_id, run_id, group_key,"
        " group_fingerprint, action, chosen_discovery_ids, member_ids, edited_label, edited_value)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning id",
        [uid, run, key, fp(key), action, list(chosen), list(members), label, value],
    ).fetchone()[0]


@pytest.fixture
def owned(two):
    eid = request(two, A)
    sid = submission(two, A, eid)
    d1 = discovery(two, A, sid, eid, attr="interest-a")
    d2 = discovery(two, A, sid, eid, attr="interest-b")
    run = make_run(two, A)
    return two, eid, d1, d2, run


def count(conn, table):
    return conn.execute(f"select count(*) from public.{table}").fetchone()[0]


def test_migration_is_repeatable_and_keeps_data(owned):
    conn, _, d1, _, run = owned
    make_group(conn, A, run, [d1])
    apply_migration(conn, "0007_reconciliation.sql")
    assert count(conn, "reconciliation_groups") == 1 and count(conn, "reconciliation_members") == 1


def test_owner_sees_only_their_own_rows(owned):
    conn, _, d1, _, run = owned
    make_group(conn, A, run, [d1])
    decision(conn, A, run, [d1])
    eid_b = request(conn, B)
    d_b = discovery(conn, B, submission(conn, B, eid_b), eid_b)
    run_b = make_run(conn, B)
    make_group(conn, B, run_b, [d_b])
    for table in ("runs", "groups", "members", "decisions"):
        with acting_as(conn, "authenticated", A):
            assert count(conn, f"reconciliation_{table}") == 1
        with acting_as(conn, "authenticated", B):
            assert count(conn, f"reconciliation_{table}") in (0, 1)
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(conn, "anon"):
            count(conn, "reconciliation_runs")


def test_user_cannot_insert_rows_for_someone_else(owned):
    conn, _, d1, _, run = owned
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(conn, "authenticated", B):
            make_run(conn, A, version=5)
    with pytest.raises((errors.InsufficientPrivilege, errors.ForeignKeyViolation)):
        with acting_as(conn, "authenticated", B):
            decision(conn, A, run, [d1])


def test_a_member_cannot_point_at_another_users_discovery(owned):
    conn, _, d1, _, run = owned
    eid_b = request(conn, B)
    d_b = discovery(conn, B, submission(conn, B, eid_b), eid_b)
    gid = make_group(conn, A, run, [d1])
    with pytest.raises(errors.ForeignKeyViolation):
        conn.execute(
            "insert into public.reconciliation_members (group_id, user_id, discovery_id, position)"
            " values (%s, %s, %s, 5)",
            [gid, A, d_b],
        )


def test_a_group_cannot_sit_in_another_users_run(owned):
    conn, _, d1, _, _ = owned
    eid_b = request(conn, B)
    d_b = discovery(conn, B, submission(conn, B, eid_b), eid_b)
    run_b = make_run(conn, B)
    with pytest.raises(errors.ForeignKeyViolation):
        make_group(conn, A, run_b, [d_b])


@pytest.mark.parametrize(
    "statement",
    [
        "update public.reconciliation_runs set version = 9",
        "delete from public.reconciliation_runs",
        "update public.reconciliation_groups set kind = 'unique'",
        "delete from public.reconciliation_groups",
        "delete from public.reconciliation_members",
        "update public.reconciliation_decisions set action = 'reject'",
        "delete from public.reconciliation_decisions",
    ],
)
def test_runs_groups_and_decisions_are_immutable_for_users(owned, statement):
    conn, _, d1, _, run = owned
    make_group(conn, A, run, [d1])
    decision(conn, A, run, [d1])
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(conn, "authenticated", A):
            conn.execute(statement)


def test_decision_shapes_are_enforced(owned):
    conn, _, d1, d2, run = owned
    bad = [
        dict(action="accept"),  # no choice
        dict(action="accept", chosen=[d1, d2]),  # two choices
        dict(action="keep_multiple", chosen=[d1]),  # one choice
        dict(action="edit"),  # no text
        dict(action="edit", label="L", value="V", chosen=[d1]),
        dict(action="reject", chosen=[d1]),
        dict(action="defer", label="L", value="V"),
        dict(action="accept", chosen=[uuid.uuid4()]),  # not a member
        dict(action="nonsense"),
        dict(action="edit", label="bad\nline", value="V"),
    ]
    for kwargs in bad:
        with pytest.raises(errors.CheckViolation):
            with conn.transaction():
                decision(conn, A, run, [d1, d2], **kwargs)
    decision(conn, A, run, [d1, d2], action="accept", chosen=[d1])
    decision(conn, A, run, [d1, d2], action="keep_multiple", chosen=[d1, d2])
    decision(conn, A, run, [d1, d2], action="edit", label="L", value="V")
    decision(conn, A, run, [d1, d2], action="reject")


def test_only_agreement_and_unique_groups_carry_a_proposal(owned):
    conn, _, d1, d2, run = owned
    with pytest.raises(errors.CheckViolation):
        conn.execute(
            "insert into public.reconciliation_groups (run_id, user_id, position, group_key, kind,"
            " category, basis, independent_providers, proposed_discovery_id, group_fingerprint)"
            " values (%s, %s, 3, 'k', 'contradiction', 'interest', 'explicit', 2, %s, %s)",
            [run, A, d1, fp("k")],
        )


def test_deleting_a_discovery_removes_its_groups_and_decisions_only(owned):
    conn, _, d1, d2, run = owned
    make_group(conn, A, run, [d1, d2], key="interest/shared", kind="variation", position=0)
    make_group(conn, A, run, [d2], key="interest/other", position=1)
    decision(conn, A, run, [d1, d2], key="interest/shared")
    decision(conn, A, run, [d2], key="interest/other")
    conn.execute("delete from public.discoveries where id = %s", [d1])
    keys = [r[0] for r in conn.execute("select group_key from public.reconciliation_groups")]
    assert keys == ["interest/other"]
    assert [
        r[0] for r in conn.execute("select group_key from public.reconciliation_decisions")
    ] == ["interest/other"]
    assert count(conn, "reconciliation_runs") == 1


def test_deleting_an_extraction_purges_everything_that_referenced_it(owned):
    conn, eid, d1, d2, run = owned
    make_group(conn, A, run, [d1, d2], kind="variation")
    decision(conn, A, run, [d1, d2])
    conn.execute("delete from public.extraction_requests where id = %s", [eid])
    for table in ("groups", "members", "decisions"):
        assert count(conn, f"reconciliation_{table}") == 0


def test_deleting_through_the_owner_role_also_purges(owned):
    conn, eid, d1, d2, run = owned
    make_group(conn, A, run, [d1, d2], kind="variation")
    decision(conn, A, run, [d1, d2])
    with acting_as(conn, "authenticated", A):
        assert (
            conn.execute("delete from public.extraction_requests where id=%s", [eid]).rowcount == 1
        )
    assert (
        count(conn, "reconciliation_groups") == 0 and count(conn, "reconciliation_decisions") == 0
    )


def test_deleting_a_user_removes_all_their_reconciliation_rows(owned):
    conn, _, d1, d2, run = owned
    make_group(conn, A, run, [d1, d2], kind="variation")
    decision(conn, A, run, [d1, d2])
    conn.execute("delete from auth.users where id = %s", [A])
    for table in ("runs", "groups", "members", "decisions"):
        assert count(conn, f"reconciliation_{table}") == 0
