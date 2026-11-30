"""SQL for card proposals (spec 07). Parameterized; scoped to the caller by RLS and by user id."""

import uuid
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

_COLS = (
    "id, concept_key, attribute_ids, identity_revision, identity_hash, provider, model,"
    " request_id, instruction_version, payload_hash, content, content_hash, usage, status,"
    " card_id, created_at, decided_at"
)


def insert(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    *,
    concept_key: str,
    attribute_ids: list[uuid.UUID],
    identity_revision: int,
    identity_hash: str,
    provider: str,
    model: str,
    request_id: str | None,
    instruction_version: str,
    payload_hash: str,
    content: dict[str, Any],
    content_hash: str,
    usage: dict[str, int],
) -> uuid.UUID:
    return conn.execute(
        "insert into public.card_proposals (user_id, concept_key, attribute_ids,"
        " identity_revision, identity_hash, provider, model, request_id, instruction_version,"
        " payload_hash, content, content_hash, usage)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id",
        [user_id, concept_key, attribute_ids, identity_revision, identity_hash, provider, model,
         request_id, instruction_version, payload_hash, Jsonb(content), content_hash,
         Jsonb(usage)],
    ).fetchone()[0]  # fmt: skip


def get(
    conn: psycopg.Connection, user_id: uuid.UUID, proposal_id: uuid.UUID, lock: bool = False
) -> dict[str, Any] | None:
    sql = f"select {_COLS} from public.card_proposals where user_id = %s and id = %s"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql + (" for update" if lock else ""), [user_id, proposal_id])
        return cur.fetchone()


def list_by_status(
    conn: psycopg.Connection, user_id: uuid.UUID, status: str | None
) -> list[dict[str, Any]]:
    sql = f"select {_COLS} from public.card_proposals where user_id = %s"
    params: list[Any] = [user_id]
    if status is not None:
        sql += " and status = %s"
        params.append(status)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql + " order by created_at desc, id limit 50", params)
        return cur.fetchall()


def accept(
    conn: psycopg.Connection, user_id: uuid.UUID, proposal_id: uuid.UUID, card_id: uuid.UUID
) -> None:
    conn.execute(
        "update public.card_proposals set status = 'accepted', card_id = %s, decided_at = now()"
        " where user_id = %s and id = %s and status = 'proposed'",
        [card_id, user_id, proposal_id],
    )


def reject(conn: psycopg.Connection, user_id: uuid.UUID, proposal_id: uuid.UUID) -> None:
    conn.execute(
        "update public.card_proposals set status = 'rejected', decided_at = now()"
        " where user_id = %s and id = %s and status = 'proposed'",
        [user_id, proposal_id],
    )
