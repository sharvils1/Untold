"""Migration 0010 (AI proposals, avatars, usage) on PostgreSQL with the Supabase shim (not real
Supabase)."""

import json
import uuid

import pytest
from dbutil import acting_as, apply_migration
from psycopg import errors
from psycopg.types.json import Jsonb
from test_cards_migration import HASH, KEY, A, B, card, content, count, revision

IDS = [uuid.uuid4()]


@pytest.fixture
def two(db):
    for uid in (A, B):
        db.execute("insert into auth.users (id, email) values (%s, %s)", [uid, f"{uid}@x.test"])
    return db


def proposal(conn, uid, **over):
    row = {
        "user_id": uid, "concept_key": KEY, "attribute_ids": IDS, "identity_revision": 1,
        "identity_hash": HASH, "provider": "fake", "model": "m", "instruction_version": "v1",
        "payload_hash": HASH, "content": Jsonb(content()), "content_hash": HASH,
    } | over  # fmt: skip
    return conn.execute(
        f"insert into public.card_proposals ({', '.join(row)}) values"
        f" ({', '.join(['%s'] * len(row))}) returning id",
        list(row.values()),
    ).fetchone()[0]


def avatar(conn, uid, **over):
    row = {
        "user_id": uid, "spec": Jsonb({"mode": "abstract"}), "prompt_hash": HASH,
        "provider": "fake", "model": "m", "size": "1024x1024", "quality": "low",
    } | over  # fmt: skip
    return conn.execute(
        f"insert into public.avatars ({', '.join(row)}) values ({', '.join(['%s'] * len(row))})"
        " returning id",
        list(row.values()),
    ).fetchone()[0]


def succeed(conn, uid, aid, **over):
    values = {"status": "succeeded", "storage_path": f"{uid}/{aid}.png", "mime": "image/png",
              "bytes": 10, "finished_at": "now()"} | over  # fmt: skip
    sets = ", ".join(f"{k} = {v if k == 'finished_at' else '%s'}" for k, v in values.items())
    conn.execute(
        f"update public.avatars set {sets} where id = %s",
        [v for k, v in values.items() if k != "finished_at"] + [aid],
    )


def test_migration_is_rerunnable(two):
    apply_migration(two, "0010_ai_expression.sql")
    apply_migration(two, "0010_ai_expression.sql")


def test_proposals_are_owner_only(two):
    with acting_as(two, "authenticated", A):
        proposal(two, A)
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            proposal(two, B)
    with acting_as(two, "authenticated", B):
        assert count(two, "card_proposals") == 0


def test_proposal_content_is_immutable_and_decided_once(two):
    with acting_as(two, "authenticated", A):
        pid = proposal(two, A)
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            two.execute("update public.card_proposals set content_hash = %s where id = %s",
                        ["b" * 64, pid])  # fmt: skip
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute("update public.card_proposals set status = 'accepted' where id = %s", [pid])
        two.execute("update public.card_proposals set status = 'rejected', decided_at = now()"
                    " where id = %s", [pid])  # fmt: skip
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute(
                "update public.card_proposals set status = 'accepted', card_id = %s,"
                " decided_at = now() where id = %s", [uuid.uuid4(), pid],
            )  # fmt: skip


def test_proposal_content_shape_is_enforced(two):
    with acting_as(two, "authenticated", A):
        with pytest.raises(errors.CheckViolation), two.transaction():
            proposal(two, A, attribute_ids=[])
        with pytest.raises(errors.CheckViolation), two.transaction():
            proposal(two, A, content=Jsonb({**content(), "claims": []}))
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            proposal(two, A, status="accepted")  # policy: new proposals start proposed


def test_ai_revisions_need_provenance_and_it_is_immutable(two):
    prov = Jsonb({"proposal_id": str(uuid.uuid4()), "model": "m"})
    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        with pytest.raises(errors.CheckViolation), two.transaction():
            revision(two, A, cid, origin="ai_proposed")  # AI origin without provenance
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute(
                "insert into public.card_revisions (user_id, card_id, revision, origin,"
                " identity_revision, identity_hash, variant, content, content_hash, provenance)"
                " values (%s, %s, 1, 'generated', 1, %s, 0, %s, %s, %s)",
                [A, cid, HASH, Jsonb(content()), HASH, prov],
            )  # provenance on a non-AI origin
        two.execute(
            "insert into public.card_revisions (user_id, card_id, revision, origin,"
            " identity_revision, identity_hash, variant, content, content_hash, provenance)"
            " values (%s, %s, 1, 'ai_proposed', 1, %s, 0, %s, %s, %s)",
            [A, cid, HASH, Jsonb(content()), HASH, prov],
        )
    with pytest.raises(errors.CheckViolation):  # even the table owner is refused by the trigger
        two.execute("update public.card_revisions set provenance = '{}'::jsonb")


def test_avatars_are_owner_only_and_start_pending(two):
    with acting_as(two, "authenticated", A):
        aid = avatar(two, A)
        assert two.execute("select status, selected from public.avatars").fetchone() == (
            "pending", False)  # fmt: skip
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            avatar(two, B)
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            avatar(two, A, status="succeeded")
    with acting_as(two, "authenticated", B):
        assert count(two, "avatars") == 0
        two.execute("delete from public.avatars where id = %s", [aid])
    with acting_as(two, "authenticated", A):
        assert count(two, "avatars") == 1  # B's delete matched nothing


def test_avatar_states_and_paths(two):
    with acting_as(two, "authenticated", A):
        aid = avatar(two, A)
        with pytest.raises(errors.CheckViolation), two.transaction():
            succeed(two, A, aid, storage_path=f"{B}/x.png")  # another user's prefix
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute("update public.avatars set status = 'succeeded' where id = %s", [aid])
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute("update public.avatars set status = 'failed' where id = %s", [aid])
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute("update public.avatars set selected = true where id = %s", [aid])
        succeed(two, A, aid)
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute("update public.avatars set status = 'failed' where id = %s", [aid])
        with pytest.raises(errors.CheckViolation), two.transaction():
            two.execute("update public.avatars set bytes = 99 where id = %s", [aid])
        with pytest.raises(errors.InsufficientPrivilege), two.transaction():
            two.execute("update public.avatars set prompt_hash = %s where id = %s", ["b" * 64, aid])


def test_only_one_avatar_is_selected(two):
    with acting_as(two, "authenticated", A):
        first, second = avatar(two, A), avatar(two, A)
        for a in (first, second):
            succeed(two, A, a)
        two.execute("update public.avatars set selected = true where id = %s", [first])
        with pytest.raises(errors.UniqueViolation), two.transaction():
            two.execute("update public.avatars set selected = true where id = %s", [second])


def test_photo_use_requires_consent_record(two):
    with acting_as(two, "authenticated", A):
        with pytest.raises(errors.CheckViolation), two.transaction():
            avatar(two, A, used_photo=True)
        avatar(two, A, used_photo=True, consent_version="v1", consent_at="2024-01-01T00:00:00Z")


def test_usage_is_read_only_and_owner_only(two):
    two.execute("insert into public.ai_usage (user_id, kind, model) values (%s, 'image', 'm')", [A])
    with acting_as(two, "authenticated", A):
        assert count(two, "ai_usage") == 1  # own row is readable
        for sql in (
            "insert into public.ai_usage (user_id, kind, model) values (%s, 'image', 'm')",
            "update public.ai_usage set outcome = 'released' where user_id = %s",
            "delete from public.ai_usage where user_id = %s",
        ):
            with pytest.raises(errors.InsufficientPrivilege), two.transaction():
                two.execute(sql, [A])
    with acting_as(two, "authenticated", B):
        assert count(two, "ai_usage") == 0


def test_erase_removes_ai_rows_for_the_caller_only_but_keeps_usage(two):
    two.execute("insert into public.ai_usage (user_id, kind, model) values (%s, 'text', 'm')", [A])
    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        revision(two, A, cid)
        proposal(two, A)
        avatar(two, A)
    with acting_as(two, "authenticated", B):
        proposal(two, B)
        avatar(two, B)
    with acting_as(two, "authenticated", A):
        result = two.execute("select public.identity_erase()").fetchone()[0]
    assert result["cards_deleted"] == 1 and result["proposals_deleted"] == 1
    assert result["avatars_deleted"] == 1
    assert count(two, "card_proposals", f"user_id = '{A}'") == 0
    assert count(two, "avatars", f"user_id = '{A}'") == 0
    # Usage backs the limits, so erasing the identity must not reset it. It goes with the account.
    assert count(two, "ai_usage", f"user_id = '{A}'") == 1
    assert count(two, "card_proposals", f"user_id = '{B}'") == 1
    assert count(two, "avatars", f"user_id = '{B}'") == 1


def test_account_deletion_cascades(two):
    with acting_as(two, "authenticated", A):
        proposal(two, A)
        avatar(two, A)
    two.execute("delete from auth.users where id = %s", [A])
    assert count(two, "card_proposals") == 0 and count(two, "avatars") == 0


def test_private_bucket_is_created_only_where_storage_exists(two):
    two.execute("create schema storage")
    two.execute(
        "create table storage.buckets (id text primary key, name text, public boolean,"
        " file_size_limit bigint, allowed_mime_types text[])"
    )
    apply_migration(two, "0010_ai_expression.sql")
    row = two.execute("select public, file_size_limit, allowed_mime_types from storage.buckets"
                      " where id = 'avatar-drafts'").fetchone()  # fmt: skip
    assert row == (False, 10485760, ["image/png", "image/jpeg", "image/webp"])
    _ = json
