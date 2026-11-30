"""Usage reservation and rate limits (spec 07 requirement 25).

A call is reserved (and committed) before the provider is called, under a per-user advisory lock, so
concurrent requests cannot exceed a limit and a crash still leaves the attempt counted. Windows are
rolling and measured by the database clock. Rows hold no content.
"""

import math
import uuid
from dataclasses import dataclass

import psycopg

from app.config import AISettings
from app.errors import ApiError

COUNTED = ("reserved", "succeeded")  # outcomes that use up the hour and day quota
WINDOWS = (("minute", "1 minute"), ("hour", "1 hour"), ("day", "1 day"))


@dataclass(frozen=True)
class Quota:
    limit: int | None
    used: int
    retry_after: int  # seconds until one slot frees (0 when there is room)

    @property
    def left(self) -> int | None:
        return None if self.limit is None else max(self.limit - self.used, 0)


def limits_for(kind: str, s: AISettings) -> dict[str, int | None]:
    if kind == "image":
        return {"minute": s.ai_per_minute, "hour": s.ai_per_hour, "day": s.ai_per_day}
    return {"minute": s.ai_per_minute, "hour": s.ai_text_per_hour, "day": None}


def _lock(conn: psycopg.Connection, uid: uuid.UUID) -> None:
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s, 7))", [f"ai-usage:{uid}"])


def snapshot(
    conn: psycopg.Connection, uid: uuid.UUID, kind: str, s: AISettings
) -> dict[str, Quota]:
    """Used and remaining in each window. The minute window counts every attempt that was not
    released, so failing calls cannot be repeated without limit."""
    parts = []
    for name, interval in WINDOWS:
        outcomes = (
            "outcome <> 'released'" if name == "minute" else "outcome in ('reserved','succeeded')"
        )
        recent = f"{outcomes} and created_at > now() - interval '{interval}'"
        parts.append(
            f"count(*) filter (where {recent}),"
            f" coalesce(extract(epoch from (min(created_at) filter (where {recent})"
            f" + interval '{interval}' - now())), 0)"
        )
    row = conn.execute(
        f"select {', '.join(parts)} from public.ai_usage where user_id = %s and kind = %s",
        [uid, kind],
    ).fetchone()
    configured = limits_for(kind, s)
    return {
        name: Quota(configured[name], int(row[2 * i]), max(math.ceil(float(row[2 * i + 1])), 0))
        for i, (name, _) in enumerate(WINDOWS)
    }


def reserve(conn: psycopg.Connection, uid: uuid.UUID, kind: str, model: str, s: AISettings) -> int:
    """Check the limits and record the attempt. Raises ApiError 429 or 503 (image ceiling)."""
    _lock(conn, uid)
    for name, quota in snapshot(conn, uid, kind, s).items():
        if quota.limit is not None and quota.used >= quota.limit:
            wait = max(quota.retry_after, 1)
            raise ApiError(
                "rate_limited",
                f"You have used the {name} allowance for this. Try again in about {wait} seconds.",
                429,
                {"window": name, "retry_after": wait},
                {"Retry-After": str(wait)},
            )
    if kind == "image":
        used = conn.execute("select public.ai_image_usage_last_day()").fetchone()[0]
        if used >= s.ai_daily_image_ceiling:
            raise ApiError(
                "capacity_reached",
                "The mirror has made all the pictures it can for today. Try again tomorrow.",
                503,
            )
    return conn.execute(
        "insert into public.ai_usage (user_id, kind, model) values (%s, %s, %s) returning id",
        [uid, kind, model],
    ).fetchone()[0]


def finish(conn: psycopg.Connection, usage_id: int, outcome: str) -> None:
    """Close an attempt: 'succeeded', 'failed' (counts in the minute window only) or 'released'
    (the provider produced nothing; it counts nowhere)."""
    assert outcome in ("succeeded", "failed", "released")
    conn.execute("update public.ai_usage set outcome = %s where id = %s", [outcome, usage_id])
