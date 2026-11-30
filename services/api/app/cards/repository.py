"""SQL for cards. Parameterized; the session is scoped to the caller by RLS and every query also
filters by user id."""

import uuid
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

_CARD = (
    "select c.id, c.concept_key, c.lens, c.version, c.current_revision, c.visibility,"
    " c.created_at, c.updated_at, r.origin, r.identity_revision, r.identity_hash, r.snapshot_id,"
    " r.variant, r.content, r.content_hash, r.provenance"
    " from public.cards c join public.card_revisions r"
    " on r.card_id = c.id and r.revision = c.current_revision"
)


def list_cards(conn: psycopg.Connection, user_id: uuid.UUID) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_CARD + " where c.user_id = %s order by c.created_at, c.id", [user_id])
        return cur.fetchall()


def get_card(
    conn: psycopg.Connection, user_id: uuid.UUID, card_id: uuid.UUID, lock: bool = False
) -> dict[str, Any] | None:
    sql = _CARD + " where c.user_id = %s and c.id = %s" + (" for update of c" if lock else "")
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, [user_id, card_id])
        return cur.fetchone()


def insert_card(conn: psycopg.Connection, user_id: uuid.UUID, key: str, lens: str) -> uuid.UUID:
    return conn.execute(
        "insert into public.cards (user_id, concept_key, lens) values (%s, %s, %s) returning id",
        [user_id, key, lens],
    ).fetchone()[0]


def insert_revision(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    card_id: uuid.UUID,
    revision: int,
    origin: str,
    identity_revision: int,
    identity_hash: str,
    snapshot_id: uuid.UUID | None,
    variant: int,
    content: dict[str, Any],
    content_hash: str,
    provenance: dict[str, Any] | None = None,
) -> None:
    conn.execute(
        "insert into public.card_revisions (user_id, card_id, revision, origin, identity_revision,"
        " identity_hash, snapshot_id, variant, content, content_hash, provenance)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        [user_id, card_id, revision, origin, identity_revision, identity_hash, snapshot_id,
         variant, Jsonb(content), content_hash,
         None if provenance is None else Jsonb(provenance)],
    )  # fmt: skip


def bump(conn: psycopg.Connection, user_id: uuid.UUID, card_id: uuid.UUID, version: int) -> bool:
    """Move the card to its next version and revision. False if the version moved meanwhile."""
    row = conn.execute(
        "update public.cards set version = version + 1, current_revision = current_revision + 1"
        " where user_id = %s and id = %s and version = %s returning id",
        [user_id, card_id, version],
    ).fetchone()
    return row is not None


def revisions(
    conn: psycopg.Connection, user_id: uuid.UUID, card_id: uuid.UUID
) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select revision, origin, identity_revision, identity_hash, snapshot_id, variant,"
            " content, content_hash, provenance, created_at from public.card_revisions"
            " where user_id = %s and card_id = %s order by revision desc",
            [user_id, card_id],
        )
        return cur.fetchall()


def delete_card(conn: psycopg.Connection, user_id: uuid.UUID, card_id: uuid.UUID) -> int:
    """Delete the card and (by cascade) its revisions. Returns how many revisions went."""
    n = conn.execute(
        "select count(*) from public.card_revisions where user_id = %s and card_id = %s",
        [user_id, card_id],
    ).fetchone()[0]
    conn.execute("delete from public.cards where user_id = %s and id = %s", [user_id, card_id])
    return int(n)
