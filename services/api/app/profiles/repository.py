import uuid

import psycopg
from psycopg.rows import class_row

from app.profiles.schemas import ProfileOut, ProfileUpdate

_COLUMNS = "user_id, display_name, introduction, interests, onboarded_at, created_at, updated_at"


def get_profile(conn: psycopg.Connection, user_id: uuid.UUID) -> ProfileOut | None:
    """Read one profile. Row-level security still restricts the result to the caller's own row,
    so passing another user's id returns None rather than their data."""
    with conn.cursor(row_factory=class_row(ProfileOut)) as cur:
        cur.execute(f"select {_COLUMNS} from public.profiles where user_id = %s", [user_id])
        return cur.fetchone()


def update_profile(
    conn: psycopg.Connection, user_id: uuid.UUID, update: ProfileUpdate
) -> ProfileOut | None:
    """Replace the onboarding fields. `onboarded_at` is set the first time only. Row-level
    security and column privileges apply, so only the caller's own row can change."""
    with conn.cursor(row_factory=class_row(ProfileOut)) as cur:
        cur.execute(
            "update public.profiles set display_name = %s, introduction = %s, interests = %s,"
            " onboarded_at = coalesce(onboarded_at, now())"
            f" where user_id = %s returning {_COLUMNS}",
            [update.display_name, update.introduction, update.interests, user_id],
        )
        return cur.fetchone()
