"""Migration 0008 on PostgreSQL with the Supabase shim (not real Supabase)."""

import json
import uuid

import pytest
from dbutil import acting_as, apply_migration
from psycopg import errors
from test_extraction_migrations import discovery, request, submission
from test_reconciliation_migration import decision, make_group, make_run

A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
HASH = "a" * 64


@pytest.fixture
def two(db):
    for uid in (A, B):
        db.execute("insert into auth.users (id, email) values (%s, %s)", [uid, f"{uid}@x.test"])
    return db


def count(conn, table, where="true"):
    return conn.execute(f"select count(*) from public.{table} where {where}").fetchone()[0]


def attribute(
    conn,
    uid,
    key="authored/1",
    origin="authored",
    label="Folklore",
    value="Tales.",
    decision_id=None,
    run=None,
    **over,
):
    """Insert an attribute as the connection's current role. Authored by default."""
    row = {
        "user_id": uid, "attr_key": key, "origin": origin, "category": "interest",
        "label": label, "value": value, "original_label": label, "original_value": value,
        "basis": "user_stated" if origin == "authored" else "explicit",
        "confidence": None if origin == "authored" else 0.7,
        "promoted_decision_id": decision_id,
        "promoted_run_id": run if origin == "promoted" else None,
        "promoted_group_key": "interest/x" if origin == "promoted" else None,
    }  # fmt: skip
    row.update(over)
    cols = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    return conn.execute(
        f"insert into public.identity_attributes ({cols}) values ({marks}) returning id",
        list(row.values()),
    ).fetchone()[0]


def profile(conn, uid):
    conn.execute(
        "insert into public.identity_profiles (user_id) values (%s) on conflict do nothing", [uid]
    )


def bump(conn, uid):
    return conn.execute(
        "update public.identity_profiles set revision = revision + 1 where user_id = %s"
        " returning revision",
        [uid],
    ).fetchone()[0]


def revision(conn, uid, action="author"):
    profile(conn, uid)
    n = bump(conn, uid)
    rid = conn.execute(
        "insert into public.identity_revisions (user_id, revision, action) values (%s, %s, %s)"
        " returning id",
        [uid, n, action],
    ).fetchone()[0]
    return rid, n


def history(conn, uid, rid, aid):
    conn.execute(
        "insert into public.identity_attribute_history"
        " (user_id, revision_id, attribute_id, action, before, after) values"
        " (%s, %s, %s, 'author', null, %s::jsonb)",
        [uid, rid, aid, json.dumps({"label": "x"})],
    )


def snapshot(conn, uid, version=1, revision_no=1):
    return conn.execute(
        "insert into public.identity_snapshots (user_id, version, revision, content, content_hash,"
        " attribute_count) values (%s, %s, %s, '{}'::jsonb, %s, 1) returning id",
        [uid, version, revision_no, HASH],
    ).fetchone()[0]


def test_migration_is_repeatable_and_keeps_data(two):
    attribute(two, A)
    apply_migration(two, "0008_canonical_identity.sql")
    assert count(two, "identity_attributes") == 1


def test_owner_sees_only_their_own_rows_and_anon_nothing(two):
    aid = attribute(two, A)
    attribute(two, B, key="authored/2")
    rid, _ = revision(two, A)
    history(two, A, rid, aid)
    snapshot(two, A)
    for table in ("attributes", "attribute_history", "revisions", "snapshots", "profiles"):
        name = f"identity_{table}"
        with acting_as(two, "authenticated", A):
            assert count(two, name) == 1, name
        with acting_as(two, "authenticated", B):
            assert count(two, name) == (1 if table == "attributes" else 0), name
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "anon"):
            count(two, "identity_attributes")


def test_user_cannot_write_rows_for_someone_else(two):
    with pytest.raises((errors.InsufficientPrivilege, errors.CheckViolation)):
        with acting_as(two, "authenticated", B):
            attribute(two, A)
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "authenticated", B):
            two.execute("insert into public.identity_profiles (user_id) values (%s)", [A])
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "authenticated", B):
            snapshot(two, A)


@pytest.mark.parametrize(
    "over",
    [
        {"visibility": "public"},
        {"status": "edited"},
        {"version": 3},
    ],
)
def test_new_attributes_are_confirmed_private_and_version_one(two, over):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "authenticated", A):
            attribute(two, A, **over)
    with acting_as(two, "authenticated", A):
        attribute(two, A)  # the default is accepted


def test_authored_and_promoted_shapes_are_enforced(two):
    run = make_run(two, A)
    with pytest.raises(errors.CheckViolation):
        attribute(two, A, confidence=0.9)  # authored has no AI confidence
    with pytest.raises(errors.CheckViolation):
        attribute(two, A, basis="explicit")  # authored is user_stated
    with pytest.raises(errors.CheckViolation):
        attribute(two, A, key="p/1", origin="promoted", run=None)  # promoted needs a run
    with pytest.raises(errors.CheckViolation):
        attribute(two, A, key="p/2", origin="promoted", run=run, basis="user_stated")
    with pytest.raises(errors.CheckViolation):
        attribute(two, A, label="")
    with pytest.raises(errors.CheckViolation):
        attribute(two, A, value="two\nlines")
    attribute(two, A, key="p/3", origin="promoted", run=run)  # a valid promoted attribute


def test_active_key_is_unique_but_a_removed_one_frees_it(two):
    aid = attribute(two, A, key="authored/dup")
    with pytest.raises(errors.UniqueViolation):
        attribute(two, A, key="authored/dup")
    two.execute(
        "update public.identity_attributes set status='removed', version=2 where id=%s", [aid]
    )
    attribute(two, A, key="authored/dup")


def test_update_privileges_are_column_limited(two):
    aid = attribute(two, A)
    for column, value in (
        ("category", "'goal'"), ("original_label", "'x'"), ("basis", "'explicit'"),
        ("attr_key", "'k'"), ("user_id", f"'{B}'"), ("confidence", "0.5"),
    ):  # fmt: skip
        with pytest.raises(errors.InsufficientPrivilege):
            with acting_as(two, "authenticated", A):
                two.execute(
                    f"update public.identity_attributes set {column}={value} where id=%s", [aid]
                )
    with acting_as(two, "authenticated", B):
        cur = two.execute(
            "update public.identity_attributes set label='Hijack', status='edited', version=2"
            " where id=%s",
            [aid],
        )
        assert cur.rowcount == 0  # RLS hides it


def test_provenance_is_immutable_even_for_the_owner_role(two):
    aid = attribute(two, A)
    for assignment in ("category='goal'", "original_value='x'", "origin='promoted'",
                       "attr_key='z'", "basis='explicit'"):  # fmt: skip
        with pytest.raises(errors.CheckViolation):
            two.execute(
                f"update public.identity_attributes set {assignment}, version=2 where id=%s", [aid]
            )


def test_version_and_status_follow_the_rules(two):
    aid = attribute(two, A)
    up = "update public.identity_attributes set {} where id=%s"
    with pytest.raises(errors.CheckViolation):
        two.execute(up.format("label='New', status='edited'"), [aid])  # version not bumped
    with pytest.raises(errors.CheckViolation):
        two.execute(up.format("label='New', status='confirmed', version=2"), [aid])  # status lies
    two.execute(up.format("label='New', status='edited', version=2"), [aid])
    row = two.execute(
        "select status, version, original_label from public.identity_attributes where id=%s", [aid]
    ).fetchone()
    assert row == ("edited", 2, "Folklore")
    # Putting the original text back is confirmed again, not edited.
    two.execute(up.format("label='Folklore', status='confirmed', version=3"), [aid])
    with pytest.raises(errors.CheckViolation):
        two.execute(up.format("status='edited', version=4"), [aid])  # unchanged text is not edited


def test_editing_public_text_requires_going_private_and_removal_is_private(two):
    aid = attribute(two, A)
    two.execute(
        "update public.identity_attributes set visibility='public', version=2 where id=%s", [aid]
    )
    with pytest.raises(errors.CheckViolation):
        two.execute(
            "update public.identity_attributes set label='Other', status='edited', version=3"
            " where id=%s",
            [aid],
        )
    two.execute(
        "update public.identity_attributes set label='Other', status='edited', visibility='private',"
        " version=3 where id=%s",
        [aid],
    )
    two.execute(
        "update public.identity_attributes set visibility='public', version=4 where id=%s", [aid]
    )
    with pytest.raises(errors.CheckViolation):  # removed attributes cannot stay public
        two.execute(
            "update public.identity_attributes set status='removed', version=5 where id=%s", [aid]
        )
    two.execute(
        "update public.identity_attributes set status='removed', visibility='private', version=5"
        " where id=%s",
        [aid],
    )
    assert two.execute(
        "select removed_at is not null from public.identity_attributes where id=%s", [aid]
    ).fetchone()[0]
    with pytest.raises(errors.CheckViolation):  # a removed attribute is frozen
        two.execute("update public.identity_attributes set label='Z', version=6 where id=%s", [aid])
    with pytest.raises(errors.CheckViolation):  # restoring comes back private and unchanged
        two.execute(
            "update public.identity_attributes set status='edited', visibility='public', version=6"
            " where id=%s",
            [aid],
        )
    two.execute(
        "update public.identity_attributes set status='edited', version=6 where id=%s", [aid]
    )
    assert two.execute(
        "select removed_at, visibility from public.identity_attributes where id=%s", [aid]
    ).fetchone() == (None, "private")


@pytest.fixture
def promoted(two):
    eid = request(two, A)
    sid = submission(two, A, eid)
    d1 = discovery(two, A, sid, eid, attr="interest-a")
    d2 = discovery(two, A, sid, eid, attr="interest-b")
    run = make_run(two, A)
    make_group(two, A, run, [d1, d2], kind="variation")
    dec = decision(two, A, run, [d1, d2], action="accept", chosen=[d1])
    aid = attribute(two, A, key="interest/x", origin="promoted", decision_id=dec, run=run)
    for i, d in enumerate((d1, d2)):
        two.execute(
            "insert into public.identity_attribute_sources (user_id, attribute_id, discovery_id,"
            " role, position) values (%s, %s, %s, %s, %s)",
            [A, aid, d, "chosen" if i == 0 else "supporting", i],
        )
    return two, aid, d1, d2, dec


def test_a_link_cannot_point_at_another_users_discovery_or_decision(promoted):
    conn, aid, *_ = promoted
    eid_b = request(conn, B)
    d_b = discovery(conn, B, submission(conn, B, eid_b), eid_b)
    with pytest.raises(errors.ForeignKeyViolation):
        conn.execute(
            "insert into public.identity_attribute_sources (user_id, attribute_id, discovery_id,"
            " role, position) values (%s, %s, %s, 'supporting', 9)",
            [A, aid, d_b],
        )
    run_b = make_run(conn, B)
    dec_b = decision(conn, B, run_b, [d_b])
    with pytest.raises(errors.ForeignKeyViolation):
        attribute(conn, A, key="x/1", origin="promoted", decision_id=dec_b, run=run_b)


def test_source_links_are_immutable_and_cannot_be_deleted_by_users(promoted):
    conn, aid, d1, d2, _ = promoted
    for stmt in (
        "update public.identity_attribute_sources set role='supporting'",
        "update public.identity_attribute_sources set discovery_id=null",
    ):
        with pytest.raises(errors.InsufficientPrivilege):
            with acting_as(conn, "authenticated", A):
                conn.execute(stmt)
    with pytest.raises(errors.CheckViolation):
        conn.execute("update public.identity_attribute_sources set position=5")
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(conn, "authenticated", A):
            conn.execute("delete from public.identity_attribute_sources")


def test_deleting_a_discovery_clears_only_the_pointer(promoted):
    conn, aid, d1, d2, _ = promoted
    conn.execute("delete from public.discoveries where id = %s", [d1])
    rows = conn.execute(
        "select discovery_id is null from public.identity_attribute_sources"
        " where attribute_id=%s order by position",
        [aid],
    ).fetchall()
    assert rows == [(True,), (False,)]
    assert count(conn, "identity_attributes") == 1


def test_deleting_the_whole_import_leaves_the_statement_and_no_pointer(promoted):
    conn, aid, *_ = promoted
    conn.execute("delete from public.extraction_requests")
    assert count(conn, "discoveries") == 0
    assert conn.execute(
        "select bool_and(discovery_id is null), count(*) from public.identity_attribute_sources"
    ).fetchone() == (True, 2)
    row = conn.execute(
        "select status, version, promoted_decision_id from public.identity_attributes where id=%s",
        [aid],
    ).fetchone()
    assert row == ("confirmed", 1, None)  # the purged decision cleared; no bump, no history


def test_profile_revision_only_moves_forward_by_one(two):
    profile(two, A)
    for stmt in (
        "update public.identity_profiles set revision = 5",
        "update public.identity_profiles set revision = 0",
    ):
        with pytest.raises(errors.CheckViolation):
            two.execute(stmt)
    assert bump(two, A) == 1
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "authenticated", A):
            two.execute("update public.identity_profiles set user_id = %s", [B])


def test_revision_rows_must_match_the_profile_counter(two):
    profile(two, A)
    with pytest.raises(errors.CheckViolation):
        two.execute(
            "insert into public.identity_revisions (user_id, revision, action)"
            " values (%s, 1, 'author')",
            [A],
        )
    rid, n = revision(two, A)
    assert n == 1
    with pytest.raises(errors.UniqueViolation):
        two.execute(
            "insert into public.identity_revisions (user_id, revision, action)"
            " values (%s, 1, 'author')",
            [A],
        )


@pytest.mark.parametrize("role", ["authenticated", "service_role", "postgres"])
def test_revisions_history_and_snapshots_are_immutable_for_every_role(two, role):
    aid = attribute(two, A)
    rid, _ = revision(two, A)
    history(two, A, rid, aid)
    sid = snapshot(two, A)
    statements = [
        "update public.identity_snapshots set content_hash = repeat('b', 64)",
        "update public.identity_snapshots set content = '{\"x\":1}'::jsonb",
        "update public.identity_attribute_history set after = '{}'::jsonb",
        "update public.identity_revisions set action = 'edit'",
        "delete from public.identity_snapshots",
        "delete from public.identity_attribute_history",
        "delete from public.identity_revisions",
    ]
    for stmt in statements:
        with pytest.raises((errors.InsufficientPrivilege, errors.CheckViolation)):
            if role == "postgres":
                two.execute(stmt)
            else:
                with acting_as(two, role, A):
                    two.execute(stmt)
    assert count(two, "identity_snapshots", f"id = '{sid}'") == 1
    assert count(two, "identity_attribute_history") == 1


def test_attribute_delete_is_not_possible_for_users(two):
    attribute(two, A)
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "authenticated", A):
            two.execute("delete from public.identity_attributes")


def test_erase_removes_only_the_callers_identity(two):
    for uid in (A, B):
        aid = attribute(two, uid, key=f"authored/{uid}")
        rid, _ = revision(two, uid)
        history(two, uid, rid, aid)
        snapshot(two, uid)
    with acting_as(two, "authenticated", A):
        result = two.execute("select public.identity_erase()").fetchone()[0]
    assert result == {
        "cards_deleted": 0,
        "proposals_deleted": 0,
        "avatars_deleted": 0,
        "snapshots_deleted": 1,
        "revisions_deleted": 1,
        "attributes_deleted": 1,
    }
    for table in ("identity_attributes", "identity_snapshots", "identity_revisions",
                  "identity_attribute_history", "identity_profiles"):  # fmt: skip
        assert count(two, table, f"user_id = '{A}'") == 0, table
        assert count(two, table, f"user_id = '{B}'") == 1, table
    # The flag does not outlive the call: deleting afterwards is blocked again.
    with pytest.raises(errors.CheckViolation):
        two.execute("delete from public.identity_snapshots")


def test_erase_needs_a_signed_in_user(two):
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "anon"):
            two.execute("select public.identity_erase()")
    with pytest.raises(errors.InvalidAuthorizationSpecification):
        with acting_as(two, "authenticated"):  # no claims: auth.uid() is null
            two.execute("select public.identity_erase()")


def test_deleting_the_account_deletes_the_identity(two):
    aid = attribute(two, A)
    rid, _ = revision(two, A)
    history(two, A, rid, aid)
    snapshot(two, A)
    two.execute("delete from auth.users where id = %s", [A])
    for table in ("identity_attributes", "identity_snapshots", "identity_revisions",
                  "identity_attribute_history", "identity_profiles",
                  "identity_attribute_sources"):  # fmt: skip
        assert count(two, table) == 0, table
