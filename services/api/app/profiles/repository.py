import uuid

import psycopg
from psycopg.rows import class_row

from app.profiles.schemas import ProfileOut


def get_profile(conn: psycopg.Connection, user_id: uuid.UUID) -> ProfileOut | None:
    """Read one profile. Row-level security still restricts the result to the caller's own row,
    so passing another user's id returns None rather than their data."""
    with conn.cursor(row_factory=class_row(ProfileOut)) as cur:
        cur.execute(
            "select user_id, display_name, created_at, updated_at from public.profiles"
            " where user_id = %s",
            [user_id],
        )
        return cur.fetchone()
