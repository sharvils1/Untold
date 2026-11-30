"""Usage reservation and rate limits (spec 07 requirement 25).

The authoritative counters live in the database and users cannot write them: `ai_usage` is read-only
for the `authenticated` role, and reservations are made and finished only through the SECURITY
DEFINER functions `ai_usage_reserve` and `ai_usage_finish` (migration 0011). Limits come from
`public.ai_limits`; this process may only ask for stricter ones. A reservation is committed before
the provider is called, so concurrent requests cannot exceed a limit and a crash still leaves the
attempt counted. Windows are rolling and measured by the database clock. Rows hold no content.
"""

import math
import uuid
from dataclasses import dataclass, field

import psycopg

from app.config import AISettings
from app.errors import ApiError

WINDOWS = (("minute", "1 minute"), ("hour", "1 hour"), ("day", "1 day"))


@dataclass(frozen=True)
class Quota:
    limit: int | None
    used: int
    retry_after: int  # seconds until one slot frees (0 when there is room)

    @property
    def left(self) -> int | None:
        return None if self.limit is None else max(self.limit - self.used, 0)


@dataclass(frozen=True)
class Reservation:
    """A reserved attempt. `token` is the secret needed to finish it; it never leaves the server."""

    id: int
    token: str = field(repr=False)


def _lowest(a: int | None, b: int | None) -> int | None:
    values = [v for v in (a, b) if v is not None]
    return min(values) if values else None


def effective_limits(conn: psycopg.Connection, kind: str, s: AISettings) -> dict[str, int | None]:
    """The limits the database will enforce: the stricter of the table and this process."""
    row = conn.execute(
        "select per_minute, per_hour, per_day, ceiling from public.ai_limits where kind = %s",
        [kind],
    ).fetchone()
    table = dict(zip(("minute", "hour", "day", "ceiling"), row or (None,) * 4, strict=True))
    wanted = limits_for(kind, s)
    return {name: _lowest(table[name], wanted[name]) for name in ("minute", "hour", "day")}


def limits_for(kind: str, s: AISettings) -> dict[str, int | None]:
    if kind == "image":
        return {"minute": s.ai_per_minute, "hour": s.ai_per_hour, "day": s.ai_per_day}
    return {"minute": s.ai_per_minute, "hour": s.ai_text_per_hour, "day": None}


def lock(conn: psycopg.Connection, uid: uuid.UUID) -> None:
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
    configured = effective_limits(conn, kind, s)
    return {
        name: Quota(configured[name], int(row[2 * i]), max(math.ceil(float(row[2 * i + 1])), 0))
        for i, (name, _) in enumerate(WINDOWS)
    }


def reserve(
    conn: psycopg.Connection, uid: uuid.UUID, kind: str, model: str, s: AISettings
) -> Reservation:
    """Check the limits and record the attempt, inside the database. Raises ApiError 429 or 503."""
    wanted = limits_for(kind, s)
    result = conn.execute(
        "select public.ai_usage_reserve(%s, %s, %s, %s, %s, %s)",
        [kind, model, wanted["minute"], wanted["hour"], wanted["day"],
         s.ai_daily_image_ceiling if kind == "image" else None],
    ).fetchone()[0]  # fmt: skip
    if result["ok"]:
        return Reservation(int(result["id"]), str(result["token"]))
    if result["reason"] == "capacity_reached":
        raise ApiError(
            "capacity_reached",
            "The mirror has made all the pictures it can for today. Try again tomorrow.",
            503,
        )
    wait = max(int(result["retry_after"]), 1)
    raise ApiError(
        "rate_limited",
        f"You have used the {result['window']} allowance for this. "
        f"Try again in about {wait} seconds.",
        429,
        {"window": result["window"], "retry_after": wait},
        {"Retry-After": str(wait)},
    )


def finish(conn: psycopg.Connection, reservation: Reservation, outcome: str) -> bool:
    """Close an attempt: 'succeeded', 'failed' (counts in the minute window only) or 'released'
    (the provider produced nothing; it counts nowhere). Needs the reservation's secret token."""
    assert outcome in ("succeeded", "failed", "released")
    return bool(
        conn.execute(
            "select public.ai_usage_finish(%s, %s, %s)",
            [reservation.id, reservation.token, outcome],
        ).fetchone()[0]
    )
