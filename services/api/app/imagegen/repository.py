"""SQL for avatars (spec 07). Parameterized; scoped to the caller by RLS and by user id."""

import uuid
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

PENDING_TTL_MINUTES = 5
_COLS = (
    "id, status, spec, prompt_hash, used_photo, consent_version, provider, model, size, quality,"
    " request_id, usage, storage_path, mime, bytes, selected, error_code, attempts, created_at,"
    " finished_at"
)


def insert_pending(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    *,
    spec: dict[str, str],
    prompt_hash: str,
    used_photo: bool,
    consent_version: str | None,
    provider: str,
    model: str,
    size: str,
    quality: str,
) -> uuid.UUID:
    return conn.execute(
        "insert into public.avatars (user_id, spec, prompt_hash, used_photo, consent_version,"
        " consent_at, provider, model, size, quality)"
        " values (%s, %s, %s, %s, %s, case when %s then now() end, %s, %s, %s, %s) returning id",
        [user_id, Jsonb(spec), prompt_hash, used_photo, consent_version, used_photo, provider,
         model, size, quality],
    ).fetchone()[0]  # fmt: skip


def get(
    conn: psycopg.Connection, user_id: uuid.UUID, avatar_id: uuid.UUID, lock: bool = False
) -> dict[str, Any] | None:
    sql = f"select {_COLS} from public.avatars where user_id = %s and id = %s"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql + (" for update" if lock else ""), [user_id, avatar_id])
        return cur.fetchone()


def list_all(conn: psycopg.Connection, user_id: uuid.UUID) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"select {_COLS} from public.avatars where user_id = %s"
            " order by created_at desc, id limit 60",
            [user_id],
        )
        return cur.fetchall()


def expire_pending(conn: psycopg.Connection, user_id: uuid.UUID) -> int:
    """A generation that never finished (for example the server stopped) ends as failed."""
    cur = conn.execute(
        "update public.avatars set status = 'failed', error_code = 'timed_out', finished_at = now()"
        f" where user_id = %s and status = 'pending'"
        f" and created_at < now() - interval '{PENDING_TTL_MINUTES} minutes'",
        [user_id],
    )
    return cur.rowcount


def counts(conn: psycopg.Connection, user_id: uuid.UUID) -> tuple[int, int]:
    """(pending, kept): kept is pending plus succeeded."""
    row = conn.execute(
        "select count(*) filter (where status = 'pending'),"
        " count(*) filter (where status in ('pending', 'succeeded'))"
        " from public.avatars where user_id = %s",
        [user_id],
    ).fetchone()
    return int(row[0]), int(row[1])


def mark_succeeded(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    avatar_id: uuid.UUID,
    *,
    storage_path: str,
    mime: str,
    size_bytes: int,
    request_id: str | None,
    usage: dict[str, int],
    attempts: int,
) -> bool:
    cur = conn.execute(
        "update public.avatars set status = 'succeeded', storage_path = %s, mime = %s, bytes = %s,"
        " request_id = %s, usage = %s, attempts = %s, finished_at = now()"
        " where user_id = %s and id = %s and status = 'pending'",
        [storage_path, mime, size_bytes, request_id, Jsonb(usage), attempts, user_id, avatar_id],
    )
    return cur.rowcount == 1


def mark_failed(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    avatar_id: uuid.UUID,
    *,
    error_code: str,
    request_id: str | None,
    attempts: int,
) -> None:
    conn.execute(
        "update public.avatars set status = 'failed', error_code = %s, request_id = %s,"
        " attempts = %s, finished_at = now()"
        " where user_id = %s and id = %s and status = 'pending'",
        [error_code, request_id, attempts, user_id, avatar_id],
    )


def select_only(conn: psycopg.Connection, user_id: uuid.UUID, avatar_id: uuid.UUID) -> None:
    conn.execute(
        "update public.avatars set selected = false where user_id = %s and selected and id <> %s",
        [user_id, avatar_id],
    )
    conn.execute(
        "update public.avatars set selected = true where user_id = %s and id = %s",
        [user_id, avatar_id],
    )


def delete(conn: psycopg.Connection, user_id: uuid.UUID, avatar_id: uuid.UUID) -> None:
    conn.execute("delete from public.avatars where user_id = %s and id = %s", [user_id, avatar_id])


def ack_tombstones(conn: psycopg.Connection, paths: list[str]) -> int:
    """Confirm that these objects are deleted, so their tombstones can go. Own paths only."""
    if not paths:
        return 0
    return int(conn.execute("select public.media_tombstones_ack(%s)", [paths]).fetchone()[0])
