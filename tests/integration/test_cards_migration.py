"""Migration 0009 (cards) on PostgreSQL with the Supabase shim (not real Supabase)."""

import json
import uuid

import pytest
from dbutil import acting_as, apply_migration
from psycopg import errors
from psycopg.types.json import Jsonb

A = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
KEY = "c" * 64
HASH = "a" * 64


def content(n=1):
    claims = [
        {"attribute_id": str(uuid.uuid4()), "category": "interest", "label": f"L{i}",
         "value": f"V{i}", "kind": "observed", "basis": "explicit", "confidence": "0.700"}
        for i in range(n)
    ]  # fmt: skip
    return {"format": 1, "lens": "spotlight", "variant": 0, "title": "T", "claims": claims}


@pytest.fixture
def two(db):
    for uid in (A, B):
        db.execute("insert into auth.users (id, email) values (%s, %s)", [uid, f"{uid}@x.test"])
    return db


def card(conn, uid, key=KEY, **over):
    row = {"user_id": uid, "concept_key": key, "lens": "spotlight"} | over
    return conn.execute(
        f"insert into public.cards ({', '.join(row)}) values ({', '.join(['%s'] * len(row))})"
        " returning id",
        list(row.values()),
    ).fetchone()[0]


def revision(conn, uid, card_id, n=1, claims=1, snapshot_id=None, origin="generated"):
    conn.execute(
        "insert into public.card_revisions (user_id, card_id, revision, origin, identity_revision,"
        " identity_hash, snapshot_id, variant, content, content_hash)"
        " values (%s, %s, %s, %s, 1, %s, %s, 0, %s, %s)",
        [uid, card_id, n, origin, HASH, snapshot_id, Jsonb(content(claims)), HASH],
    )


def count(conn, table, where="true"):
    return conn.execute(f"select count(*) from public.{table} where {where}").fetchone()[0]


def test_migration_is_rerunnable(two):
    apply_migration(two, "0009_cards.sql")
    apply_migration(two, "0009_cards.sql")


def test_owner_creates_and_reads_only_their_own_cards(two):
    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        revision(two, A, cid)
    with acting_as(two, "authenticated", B):
        assert count(two, "cards") == 0 and count(two, "card_revisions") == 0
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            card(two, A, key="d" * 64)  # cannot write as someone else
    with acting_as(two, "authenticated", A):
        assert count(two, "cards") == 1 and count(two, "card_revisions") == 1


def test_cannot_write_a_card_or_revision_for_another_user(two):
    with acting_as(two, "authenticated", A):
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            card(two, B)
    with acting_as(two, "authenticated", B):
        bid = card(two, B)
    with acting_as(two, "authenticated", A), pytest.raises(errors.Error), two.transaction():
        revision(two, A, bid)  # composite foreign key: not A's card


def test_cards_are_private_only(two):
    with acting_as(two, "authenticated", A):
        with (
            pytest.raises((errors.CheckViolation, errors.InsufficientPrivilege)),
            two.transaction(),
        ):
            card(two, A, visibility="public")
        with pytest.raises(errors.Error), two.transaction():
            card(two, A, version=5)


def test_defaults_are_private_and_version_one(two):
    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        row = two.execute("select visibility, version, current_revision from public.cards"
                          " where id = %s", [cid]).fetchone()  # fmt: skip
    assert row == ("private", 1, 1)


def test_concept_is_unique_per_user_not_across_users(two):
    with acting_as(two, "authenticated", A):
        card(two, A)
        with pytest.raises(errors.UniqueViolation), two.transaction():
            card(two, A)
    with acting_as(two, "authenticated", B):
        card(two, B)


def test_content_shape_is_enforced(two):
    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        with pytest.raises(errors.CheckViolation), two.transaction():
            revision(two, A, cid, claims=0)
        with pytest.raises(errors.CheckViolation), two.transaction():
            revision(two, A, cid, claims=9)
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute(
                "insert into public.card_revisions (user_id, card_id, revision, origin,"
                " identity_revision, identity_hash, variant, content, content_hash)"
                " values (%s, %s, 1, 'generated', 1, %s, 0, %s, %s)",
                [A, cid, HASH, Jsonb({**content(), "format": 2}), HASH],
            )


def test_revisions_are_immutable_for_every_role(two):
    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        revision(two, A, cid)
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            two.execute("update public.card_revisions set variant = 3")
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            two.execute("delete from public.card_revisions")
    with pytest.raises(errors.CheckViolation), two.transaction():  # even the table owner
        two.execute("update public.card_revisions set variant = 3")
    with pytest.raises(errors.CheckViolation), two.transaction():
        two.execute("delete from public.card_revisions")
    assert count(two, "card_revisions") == 1


def test_card_version_and_revision_move_forward_by_one(two):
    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute("update public.cards set version = 3, current_revision = 3")
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            two.execute("update public.cards set lens = 'x'")
        two.execute("update public.cards set version = 2, current_revision = 2 where id = %s",
                    [cid])  # fmt: skip
    assert two.execute("select version from public.cards").fetchone()[0] == 2


def test_deleting_a_card_removes_its_revisions_and_only_its_own(two):
    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        revision(two, A, cid)
        revision(two, A, cid, n=2, origin="edited")
    with acting_as(two, "authenticated", B):
        card(two, B)
        assert two.execute("delete from public.cards where id = %s", [cid]).rowcount == 0
    with acting_as(two, "authenticated", A):
        assert two.execute("delete from public.cards where id = %s", [cid]).rowcount == 1
    assert count(two, "card_revisions", f"user_id = '{A}'") == 0
    assert count(two, "cards", f"user_id = '{B}'") == 1


def test_account_deletion_removes_cards(two):
    with acting_as(two, "authenticated", A):
        revision(two, A, card(two, A))
    two.execute("delete from auth.users where id = %s", [A])
    assert count(two, "cards") == 0 and count(two, "card_revisions") == 0


def _snapshot(conn, uid):
    return conn.execute(
        "insert into public.identity_snapshots (user_id, version, revision, content, content_hash,"
        " attribute_count) values (%s, 1, 1, '{}'::jsonb, %s, 1) returning id",
        [uid, HASH],
    ).fetchone()[0]


def test_erasing_a_snapshot_clears_only_the_pointer(two):
    sid = _snapshot(two, A)
    cid = card(two, A)
    revision(two, A, cid, snapshot_id=sid)
    two.execute("set untold.identity_erase = 'on'")
    two.execute("delete from public.identity_snapshots where id = %s", [sid])
    two.execute("reset untold.identity_erase")
    row = two.execute("select snapshot_id, identity_hash from public.card_revisions").fetchone()
    assert row == (None, HASH)


def test_identity_erase_deletes_the_users_cards_too(two):
    with acting_as(two, "authenticated", A):
        revision(two, A, card(two, A))
    with acting_as(two, "authenticated", B):
        revision(two, B, card(two, B))
    with acting_as(two, "authenticated", A):
        result = two.execute("select public.identity_erase()").fetchone()[0]
    assert json.loads(json.dumps(result))["cards_deleted"] == 1
    assert count(two, "cards", f"user_id = '{A}'") == 0
    assert count(two, "card_revisions", f"user_id = '{A}'") == 0
    assert count(two, "cards", f"user_id = '{B}'") == 1
