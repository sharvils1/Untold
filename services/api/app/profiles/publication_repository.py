"""SQL for public profiles (spec 09). Parameterized; owner queries run under the caller's session
(row-level security applies and every query also filters by user id). Public reads call one
allowlisted function as `anon`."""

import uuid
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

_ROW = (
    "select p.handle, p.published_at, p.show_display_name, p.show_introduction, p.show_interests,"
    " p.avatar_id, p.revision, coalesce((select array_agg(c.card_id order by c.position)"
    " from public.public_profile_cards c where c.user_id = p.user_id), '{}') as card_ids"
    " from public.public_profiles p where p.user_id = %s"
)


def get_row(conn: psycopg.Connection, user_id: uuid.UUID, lock: bool = False) -> dict | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_ROW + (" for update of p" if lock else ""), [user_id])
        return cur.fetchone()


def insert_handle(conn: psycopg.Connection, user_id: uuid.UUID, handle: str) -> None:
    conn.execute(
        "insert into public.public_profiles (user_id, handle) values (%s, %s)", [user_id, handle]
    )


def update_handle(conn: psycopg.Connection, user_id: uuid.UUID, handle: str) -> None:
    conn.execute(
        "update public.public_profiles set handle = %s where user_id = %s", [handle, user_id]
    )


def save_choices(
    conn: psycopg.Connection, user_id: uuid.UUID, cfg: dict[str, Any], publish: bool
) -> None:
    """Write the choices and (when publishing) keep the first publication time. One UPDATE always
    runs, so the revision counter moves on every confirmed change."""
    conn.execute(
        "update public.public_profiles set show_display_name = %s, show_introduction = %s,"
        " show_interests = %s, avatar_id = %s,"
        " published_at = case when %s then coalesce(published_at, now()) else published_at end"
        " where user_id = %s",
        [cfg["show_display_name"], cfg["show_introduction"], cfg["show_interests"],
         cfg["avatar_id"], publish, user_id],
    )  # fmt: skip
    conn.execute("delete from public.public_profile_cards where user_id = %s", [user_id])
    for position, card_id in enumerate(cfg["card_ids"]):
        conn.execute(
            "insert into public.public_profile_cards (user_id, card_id, position)"
            " values (%s, %s, %s)",
            [user_id, card_id, position],
        )


def unpublish(conn: psycopg.Connection, user_id: uuid.UUID) -> bool:
    row = conn.execute(
        "update public.public_profiles set published_at = null where user_id = %s"
        " returning user_id",
        [user_id],
    ).fetchone()
    return row is not None


def preview(conn: psycopg.Connection, cfg: dict[str, Any]) -> dict[str, Any]:
    return conn.execute("select public.public_profile_preview(%s)", [Jsonb(cfg)]).fetchone()[0]


def candidate_cards(conn: psycopg.Connection, user_id: uuid.UUID) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select c.id, c.lens, r.content ->> 'title' as title from public.cards c"
            " join public.card_revisions r on r.card_id = c.id and r.revision = c.current_revision"
            " where c.user_id = %s order by c.created_at, c.id",
            [user_id],
        )
        return cur.fetchall()


def candidate_avatars(conn: psycopg.Connection, user_id: uuid.UUID) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, created_at, used_photo, selected from public.avatars"
            " where user_id = %s and status = 'succeeded' order by created_at desc, id limit 60",
            [user_id],
        )
        return cur.fetchall()


def attribute_labels(
    conn: psycopg.Connection, user_id: uuid.UUID, ids: list[uuid.UUID]
) -> dict[str, str]:
    if not ids:
        return {}
    rows = conn.execute(
        "select id, label from public.identity_attributes where user_id = %s and id = any(%s)",
        [user_id, ids],
    ).fetchall()
    return {str(i): label for i, label in rows}


def active_attribute_count(conn: psycopg.Connection, user_id: uuid.UUID) -> int:
    return int(
        conn.execute(
            "select count(*) from public.identity_attributes"
            " where user_id = %s and status <> 'removed'",
            [user_id],
        ).fetchone()[0]
    )


def profile_text(conn: psycopg.Connection, user_id: uuid.UUID) -> tuple[str | None, bool, int]:
    """(display name, has introduction, interest count): the owner's own, private profile."""
    row = conn.execute(
        "select display_name, introduction is not null, cardinality(interests)"
        " from public.profiles where user_id = %s",
        [user_id],
    ).fetchone()
    return (None, False, 0) if row is None else (row[0], bool(row[1]), int(row[2]))


def public_view(conn: psycopg.Connection, handle: str) -> dict[str, Any] | None:
    return conn.execute("select public.public_profile_view(%s)", [handle]).fetchone()[0]


def public_avatar(conn: psycopg.Connection, handle: str) -> tuple[str, str] | None:
    row = conn.execute(
        "select storage_path, mime from public.public_profile_avatar(%s)", [handle]
    ).fetchone()
    return None if row is None else (row[0], row[1])
