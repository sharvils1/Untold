"""Migrations 0003 and 0005 on PostgreSQL with the Supabase shim (not real Supabase)."""

import json
import uuid

import pytest
from dbutil import acting_as, apply_migration
from psycopg import errors

A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SHA = "a" * 64
DOC = json.dumps({"schema_version": "1.0"})
EVIDENCE = json.dumps([{"provider": "claude", "kind": "observation", "text": "t"}])


@pytest.fixture
def two(db):
    for uid in (A, B):
        db.execute("insert into auth.users (id, email) values (%s, %s)", [uid, f"{uid}@x.test"])
    return db


def request(conn, uid, provider="claude"):
    eid = uuid.uuid4()
    conn.execute(
        "insert into public.extraction_requests (id, user_id, provider, prompt_version)"
        " values (%s, %s, %s, '1')",
        [eid, uid, provider],
    )
    return eid


def submission(conn, uid, eid, provider="claude", index=1, total=1, sha=SHA):
    return conn.execute(
        "insert into public.source_submissions (user_id, extraction_id, provider, chunk_index,"
        " chunk_total, schema_version, source_generated_at, document, payload_sha256)"
        " values (%s, %s, %s, %s, %s, '1.0', now(), %s::jsonb, %s) returning id",
        [uid, eid, provider, index, total, DOC, sha],
    ).fetchone()[0]


def discovery(conn, uid, sid, eid, attr="interest-x", **over):
    values = {"status": "proposed", "visibility": "private", "label": "L", "value": "V",
              "basis": "explicit", "confidence": 0.5, "category": "interest", "evidence": EVIDENCE}  # fmt: skip
    values.update(over)
    return conn.execute(
        "insert into public.discoveries (user_id, submission_id, extraction_id, attr_id, category,"
        " label, value, original_label, original_value, evidence, basis, confidence, status,"
        " visibility) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s)"
        " returning id",
        [uid, sid, eid, attr, values["category"], values["label"], values["value"], "L", "V",
         values["evidence"], values["basis"], values["confidence"], values["status"],
         values["visibility"]],
    ).fetchone()[0]  # fmt: skip


def test_migrations_apply_repeatedly_and_keep_data(two):
    eid = request(two, A)
    sid = submission(two, A, eid)
    discovery(two, A, sid, eid)
    apply_migration(two, "0003_source_submissions.sql")
    apply_migration(two, "0005_source_discoveries.sql")
    assert two.execute("select count(*) from public.discoveries").fetchone()[0] == 1


# ---- ownership -------------------------------------------------------------------------------
def test_owner_inserts_and_reads_only_their_own_rows(two):
    eid_a, eid_b = request(two, A), request(two, B)
    sid_a, sid_b = submission(two, A, eid_a), submission(two, B, eid_b)
    discovery(two, A, sid_a, eid_a)
    discovery(two, B, sid_b, eid_b)
    with acting_as(two, "authenticated", A):
        assert two.execute("select count(*) from public.extraction_requests").fetchone()[0] == 1
        assert two.execute("select count(*) from public.source_submissions").fetchone()[0] == 1
        assert two.execute("select count(*) from public.discoveries").fetchone()[0] == 1


def test_user_cannot_insert_rows_owned_by_someone_else(two):
    eid = request(two, B)
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "authenticated", A):
            two.execute(
                "insert into public.extraction_requests (id, user_id, provider, prompt_version)"
                " values (gen_random_uuid(), %s, 'claude', '1')",
                [B],
            )
    with pytest.raises((errors.InsufficientPrivilege, errors.ForeignKeyViolation)):
        with acting_as(two, "authenticated", A):
            submission(two, B, eid)


def test_user_cannot_attach_a_discovery_to_another_users_submission(two):
    eid_b = request(two, B)
    sid_b = submission(two, B, eid_b)
    with pytest.raises((errors.InsufficientPrivilege, errors.ForeignKeyViolation)):
        with acting_as(two, "authenticated", A):
            discovery(two, A, sid_b, eid_b)


def test_anon_has_no_access(two):
    for table in ("extraction_requests", "source_submissions", "discoveries"):
        with pytest.raises(errors.InsufficientPrivilege):
            with acting_as(two, "anon"):
                two.execute(f"select * from public.{table}")


def test_deleting_the_user_removes_everything(two):
    eid = request(two, A)
    sid = submission(two, A, eid)
    discovery(two, A, sid, eid)
    two.execute("delete from auth.users where id=%s", [A])
    for table in ("extraction_requests", "source_submissions", "discoveries"):
        assert two.execute(f"select count(*) from public.{table}").fetchone()[0] == 0


# ---- submissions -----------------------------------------------------------------------------
def test_submission_must_reference_an_issued_prompt_with_the_same_provider(two):
    eid = request(two, A, "claude")
    with pytest.raises(errors.ForeignKeyViolation):
        submission(two, A, eid, provider="gemini")
    with pytest.raises(errors.ForeignKeyViolation):
        submission(two, A, uuid.uuid4())


def test_one_row_per_chunk_and_consistent_totals(two):
    eid = request(two, A)
    submission(two, A, eid, index=1, total=3)
    with pytest.raises(errors.UniqueViolation):
        submission(two, A, eid, index=1, total=3)
    with pytest.raises(errors.CheckViolation):
        submission(two, A, eid, index=2, total=4)
    submission(two, A, eid, index=2, total=3)


@pytest.mark.parametrize("index,total", [(0, 1), (2, 1), (1, 11), (11, 11)])
def test_chunk_numbers_are_range_checked(two, index, total):
    with pytest.raises(errors.CheckViolation):
        submission(two, A, request(two, A), index=index, total=total)


def test_bad_hash_is_rejected(two):
    with pytest.raises(errors.CheckViolation):
        submission(two, A, request(two, A), sha="xyz")


def test_submissions_are_immutable_for_users(two):
    eid = request(two, A)
    submission(two, A, eid)
    for statement in (
        "update public.source_submissions set document = '{}'::jsonb",
        "delete from public.source_submissions",
        "update public.extraction_requests set provider = 'gemini'",
    ):
        with pytest.raises(errors.InsufficientPrivilege):
            with acting_as(two, "authenticated", A):
                two.execute(statement)


# ---- discoveries -----------------------------------------------------------------------------
@pytest.fixture
def owned(two):
    eid = request(two, A)
    sid = submission(two, A, eid)
    return two, eid, sid


@pytest.mark.parametrize("over", [{"status": "confirmed"}, {"visibility": "public"}])
def test_new_discoveries_must_be_proposed_and_private(owned, over):
    conn, eid, sid = owned
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(conn, "authenticated", A):
            discovery(conn, A, sid, eid, **over)
    discovery(conn, A, sid, eid)  # the same insert as the superuser is allowed


@pytest.mark.parametrize(
    "over",
    [
        {"category": "religion"},
        {"basis": "certain"},
        {"confidence": 1.5},
        {"label": ""},
        {"label": "x" * 81},
        {"value": "x" * 401},
        {"label": "two\nlines"},
        {"evidence": "[]"},
        {"evidence": json.dumps([{}] * 6)},
        {"evidence": "{}"},
    ],
)
def test_discovery_shape_is_checked_by_the_database(owned, over):
    conn, eid, sid = owned
    with pytest.raises(errors.CheckViolation):
        discovery(conn, A, sid, eid, **over)


def test_attribute_id_is_unique_per_submission(owned):
    conn, eid, sid = owned
    discovery(conn, A, sid, eid, attr="interest-x")
    with pytest.raises(errors.UniqueViolation):
        discovery(conn, A, sid, eid, attr="interest-x")
    with pytest.raises(errors.CheckViolation):
        discovery(conn, A, sid, eid, attr="Not A Slug")


def test_owner_can_update_only_decision_columns(owned):
    conn, eid, sid = owned
    did = discovery(conn, A, sid, eid)
    with acting_as(conn, "authenticated", A):
        conn.execute("update public.discoveries set status='confirmed' where id=%s", [did])
        conn.execute(
            "update public.discoveries set label='New', value='New v', status='edited' where id=%s",
            [did],
        )
    assert conn.execute(
        "select label, original_label, edited_at is not null from public.discoveries"
    ).fetchone() == ("New", "L", True)
    for column, value in [("evidence", "'[]'::jsonb"), ("original_label", "'x'"),
                          ("basis", "'explicit'"), ("visibility", "'public'"),
                          ("user_id", f"'{B}'"), ("submission_id", f"'{uuid.uuid4()}'")]:  # fmt: skip
        with pytest.raises(errors.InsufficientPrivilege):
            with acting_as(conn, "authenticated", A):
                conn.execute(f"update public.discoveries set {column} = {value}")


def test_text_change_requires_edited_status_and_decisions_cannot_return_to_proposed(owned):
    conn, eid, sid = owned
    did = discovery(conn, A, sid, eid)
    with pytest.raises(errors.CheckViolation):
        with acting_as(conn, "authenticated", A):
            conn.execute("update public.discoveries set label='Sneaky' where id=%s", [did])
    with acting_as(conn, "authenticated", A):
        conn.execute("update public.discoveries set status='rejected' where id=%s", [did])
    with pytest.raises(errors.CheckViolation):
        with acting_as(conn, "authenticated", A):
            conn.execute("update public.discoveries set status='proposed' where id=%s", [did])


def test_user_cannot_update_or_delete_another_users_discovery(two):
    eid_b = request(two, B)
    did = discovery(two, B, submission(two, B, eid_b), eid_b)
    with acting_as(two, "authenticated", A):
        cur = two.execute("update public.discoveries set status='rejected' where id=%s", [did])
        assert cur.rowcount == 0
    with pytest.raises(errors.InsufficientPrivilege):
        with acting_as(two, "authenticated", A):
            two.execute("delete from public.discoveries")
    assert two.execute("select status from public.discoveries").fetchone()[0] == "proposed"


def test_deleting_a_submission_cascades_to_its_discoveries(owned):
    conn, eid, sid = owned
    discovery(conn, A, sid, eid)
    conn.execute("delete from public.source_submissions where id=%s", [sid])
    assert conn.execute("select count(*) from public.discoveries").fetchone()[0] == 0


# ---- deletion (migration 0006) ---------------------------------------------------------------
def test_owner_deletes_a_request_and_everything_cascades(two):
    eid = request(two, A)
    sid = submission(two, A, eid)
    discovery(two, A, sid, eid, status="rejected")
    other = request(two, A)
    other_sid = submission(two, A, other)
    discovery(two, A, other_sid, other)
    with acting_as(two, "authenticated", A):
        cur = two.execute("delete from public.extraction_requests where id=%s", [eid])
        assert cur.rowcount == 1
        # Repeating it deletes nothing.
        assert (
            two.execute("delete from public.extraction_requests where id=%s", [eid]).rowcount == 0
        )
    for table in ("source_submissions", "discoveries"):
        assert (
            two.execute(
                f"select count(*) from public.{table} where extraction_id=%s", [eid]
            ).fetchone()[0]
            == 0
        )
    assert (
        two.execute(
            "select count(*) from public.extraction_requests where id=%s", [eid]
        ).fetchone()[0]
        == 0
    )
    # Only the targeted extraction went.
    assert two.execute("select count(*) from public.discoveries").fetchone()[0] == 1
    assert two.execute("select count(*) from public.source_submissions").fetchone()[0] == 1


def test_user_cannot_delete_another_users_request(two):
    eid = request(two, B)
    sid = submission(two, B, eid)
    discovery(two, B, sid, eid)
    with acting_as(two, "authenticated", A):
        assert (
            two.execute("delete from public.extraction_requests where id=%s", [eid]).rowcount == 0
        )
        assert two.execute("delete from public.extraction_requests").rowcount == 0
    assert two.execute("select count(*) from public.extraction_requests").fetchone()[0] == 1
    assert two.execute("select count(*) from public.source_submissions").fetchone()[0] == 1
    assert two.execute("select count(*) from public.discoveries").fetchone()[0] == 1


def test_anon_cannot_delete_and_children_still_cannot_be_deleted_directly(two):
    eid = request(two, A)
    sid = submission(two, A, eid)
    discovery(two, A, sid, eid)
    for role, uid in (("anon", None), ("authenticated", A)):
        for table in ("source_submissions", "discoveries") if uid else ("extraction_requests",):
            with pytest.raises(errors.InsufficientPrivilege):
                with acting_as(two, role, uid):
                    two.execute(f"delete from public.{table}")
    assert two.execute("select count(*) from public.discoveries").fetchone()[0] == 1
