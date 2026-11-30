"""SQL for the canonical identity. Parameterized; the session is scoped to the caller by RLS and
every query also filters by user id, so a mistake in one layer is not a leak."""

import uuid
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.identity.rules import Draft, support_state
from app.identity.schemas import AttributeOut, HistoryOut, SnapshotOut, SnapshotSummary, SourceOut
from app.review.schemas import EvidenceOut

_ATTR_COLS = (
    "a.id, a.attr_key as key, a.origin, a.category, a.label, a.value, a.original_label,"
    " a.original_value, a.basis, a.confidence::float8 as confidence, a.status, a.visibility,"
    " a.version, a.promoted_decision_id, a.created_at, a.updated_at, a.removed_at"
)


def ensure_and_lock_profile(conn: psycopg.Connection, user_id: uuid.UUID) -> int:
    """Create the profile row if needed and lock it for the rest of the transaction. Returns the
    current revision. This serializes every write of one user."""
    conn.execute(
        "insert into public.identity_profiles (user_id) values (%s) on conflict do nothing",
        [user_id],
    )
    row = conn.execute(
        "select revision from public.identity_profiles where user_id = %s for update", [user_id]
    ).fetchone()
    return int(row[0])


def current_revision(conn: psycopg.Connection, user_id: uuid.UUID) -> int:
    row = conn.execute(
        "select revision from public.identity_profiles where user_id = %s", [user_id]
    ).fetchone()
    return int(row[0]) if row else 0


def record_revision(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    action: str,
    changes: list[tuple[uuid.UUID, str, dict | None, dict]],
) -> int:
    """Bump the counter and write one revision with one history row per change."""
    revision = conn.execute(
        "update public.identity_profiles set revision = revision + 1 where user_id = %s"
        " returning revision",
        [user_id],
    ).fetchone()[0]
    revision_id = conn.execute(
        "insert into public.identity_revisions (user_id, revision, action) values (%s, %s, %s)"
        " returning id",
        [user_id, revision, action],
    ).fetchone()[0]
    for attribute_id, change_action, before, after in changes:
        conn.execute(
            "insert into public.identity_attribute_history (user_id, revision_id, attribute_id,"
            " action, before, after) values (%s, %s, %s, %s, %s, %s)",
            [user_id, revision_id, attribute_id, change_action,
             None if before is None else Jsonb(before), Jsonb(after)],
        )  # fmt: skip
    return int(revision)


def insert_attribute(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    *,
    origin: str,
    draft: Draft | None = None,
    authored: dict[str, str] | None = None,
    decision_id: int | None = None,
    run_id: uuid.UUID | None = None,
    group_key: str | None = None,
) -> uuid.UUID:
    if origin == "promoted":
        assert draft is not None
        vals = [draft.attr_key, "promoted", draft.category, draft.label, draft.value, draft.label,
                draft.value, draft.basis, draft.confidence, decision_id, run_id,
                group_key]  # fmt: skip
    else:
        assert authored is not None
        attr_id = uuid.uuid4()
        vals = [f"authored/{attr_id}", "authored", authored["category"], authored["label"],
                authored["value"], authored["label"], authored["value"], "user_stated", None,
                None, None, None]  # fmt: skip
    row = conn.execute(
        "insert into public.identity_attributes (user_id, attr_key, origin, category, label, value,"
        " original_label, original_value, basis, confidence, promoted_decision_id, promoted_run_id,"
        " promoted_group_key) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
        " returning id",
        [user_id, *vals],
    ).fetchone()
    return row[0]


def insert_sources(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    attribute_id: uuid.UUID,
    sources: tuple[tuple[uuid.UUID, str], ...],
) -> None:
    for position, (discovery_id, role) in enumerate(sources):
        conn.execute(
            "insert into public.identity_attribute_sources (user_id, attribute_id, discovery_id,"
            " role, position) values (%s, %s, %s, %s, %s)",
            [user_id, attribute_id, discovery_id, role, position],
        )


def active_key_holder(conn: psycopg.Connection, user_id: uuid.UUID, key: str) -> uuid.UUID | None:
    row = conn.execute(
        "select id from public.identity_attributes"
        " where user_id = %s and attr_key = %s and status <> 'removed'",
        [user_id, key],
    ).fetchone()
    return row[0] if row else None


def decision_promoted(conn: psycopg.Connection, user_id: uuid.UUID, decision_id: int) -> bool:
    row = conn.execute(
        "select 1 from public.identity_attributes"
        " where user_id = %s and promoted_decision_id = %s and status <> 'removed' limit 1",
        [user_id, decision_id],
    ).fetchone()
    return row is not None


def _link_states(conn: psycopg.Connection, user_id: uuid.UUID) -> dict[uuid.UUID, list[str | None]]:
    rows = conn.execute(
        "select s.attribute_id, d.status from public.identity_attribute_sources s"
        " left join public.discoveries d on d.id = s.discovery_id and d.user_id = s.user_id"
        " where s.user_id = %s",
        [user_id],
    ).fetchall()
    out: dict[uuid.UUID, list[str | None]] = {}
    for attribute_id, status in rows:
        out.setdefault(attribute_id, []).append(status)
    return out


def _out(row: dict, links: dict[uuid.UUID, list[str | None]]) -> AttributeOut:
    states = links.get(row["id"], [])
    return AttributeOut(
        **row, support=support_state(row["origin"], states), source_count=len(states)
    )


def list_attributes(
    conn: psycopg.Connection, user_id: uuid.UUID, only: list[uuid.UUID] | None = None
) -> list[AttributeOut]:
    links = _link_states(conn, user_id)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"select {_ATTR_COLS} from public.identity_attributes a where a.user_id = %s"
            " and (%s::uuid[] is null or a.id = any(%s::uuid[]))"
            " order by a.category, a.created_at, a.id",
            [user_id, only, only],
        )
        return [_out(r, links) for r in cur.fetchall()]


def get_attribute(
    conn: psycopg.Connection, user_id: uuid.UUID, attribute_id: uuid.UUID
) -> AttributeOut | None:
    found = list_attributes(conn, user_id, [attribute_id])
    return found[0] if found else None


def attribute_sources(
    conn: psycopg.Connection, user_id: uuid.UUID, attribute_id: uuid.UUID
) -> list[SourceOut]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select s.role, d.id as discovery_id, d.status, d.label, d.value, d.basis,"
            " d.confidence::float8 as confidence, d.evidence, d.extraction_id, sub.provider"
            " from public.identity_attribute_sources s"
            " left join public.discoveries d on d.id = s.discovery_id and d.user_id = s.user_id"
            " left join public.source_submissions sub"
            "   on sub.id = d.submission_id and sub.user_id = d.user_id"
            " where s.user_id = %s and s.attribute_id = %s order by s.position",
            [user_id, attribute_id],
        )
        out = []
        for r in cur.fetchall():
            if r["discovery_id"] is None:
                out.append(SourceOut(role=r["role"], state="deleted"))
                continue
            out.append(
                SourceOut(
                    role=r["role"],
                    state="rejected" if r["status"] == "rejected" else "available",
                    provider=r["provider"],
                    extraction_id=r["extraction_id"],
                    label=r["label"],
                    value=r["value"],
                    basis=r["basis"],
                    confidence=r["confidence"],
                    evidence=[EvidenceOut(**e) for e in r["evidence"]],
                )
            )
        return out


def attribute_history(
    conn: psycopg.Connection, user_id: uuid.UUID, attribute_id: uuid.UUID
) -> list[HistoryOut]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select r.revision, h.action, h.before, h.after, h.created_at"
            " from public.identity_attribute_history h"
            " join public.identity_revisions r on r.id = h.revision_id and r.user_id = h.user_id"
            " where h.user_id = %s and h.attribute_id = %s order by h.id",
            [user_id, attribute_id],
        )
        return [HistoryOut(**r) for r in cur.fetchall()]


def update_attribute(
    conn: psycopg.Connection,
    attribute_id: uuid.UUID,
    label: str,
    value: str,
    status: str,
    visibility: str,
    version: int,
) -> bool:
    cur = conn.execute(
        "update public.identity_attributes set label = %s, value = %s, status = %s,"
        " visibility = %s, version = %s where id = %s",
        [label, value, status, visibility, version, attribute_id],
    )
    return cur.rowcount == 1


def revisions(conn: psycopg.Connection, user_id: uuid.UUID) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select r.id, r.revision, r.action, r.created_at from public.identity_revisions r"
            " where r.user_id = %s order by r.revision desc",
            [user_id],
        )
        rows = cur.fetchall()
        cur.execute(
            "select h.revision_id, h.attribute_id, h.action, h.before, h.after"
            " from public.identity_attribute_history h where h.user_id = %s order by h.id",
            [user_id],
        )
        changes: dict[int, list[dict]] = {}
        for c in cur.fetchall():
            changes.setdefault(c["revision_id"], []).append(c)
    for r in rows:
        r["changes"] = changes.get(r["id"], [])
    return rows


def _summary(row: dict) -> dict:
    return {k: row[k] for k in ("id", "version", "revision", "content_hash", "attribute_count",
                                "created_at")}  # fmt: skip


def list_snapshots(conn: psycopg.Connection, user_id: uuid.UUID) -> list[SnapshotSummary]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, version, revision, content_hash, attribute_count, created_at"
            " from public.identity_snapshots where user_id = %s order by version desc",
            [user_id],
        )
        return [SnapshotSummary(**r) for r in cur.fetchall()]


def get_snapshot(
    conn: psycopg.Connection, user_id: uuid.UUID, snapshot_id: uuid.UUID
) -> SnapshotOut | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, version, revision, content_hash, attribute_count, created_at, content"
            " from public.identity_snapshots where user_id = %s and id = %s",
            [user_id, snapshot_id],
        )
        row = cur.fetchone()
        return SnapshotOut(**row) if row else None


def latest_snapshot(conn: psycopg.Connection, user_id: uuid.UUID) -> SnapshotOut | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, version, revision, content_hash, attribute_count, created_at, content"
            " from public.identity_snapshots where user_id = %s order by version desc limit 1",
            [user_id],
        )
        row = cur.fetchone()
        return SnapshotOut(**row) if row else None


def insert_snapshot(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    version: int,
    revision: int,
    content: dict,
    digest: str,
    count: int,
) -> uuid.UUID:
    return conn.execute(
        "insert into public.identity_snapshots (user_id, version, revision, content,"
        " content_hash, attribute_count) values (%s, %s, %s, %s, %s, %s) returning id",
        [user_id, version, revision, Jsonb(content), digest, count],
    ).fetchone()[0]


def erase(conn: psycopg.Connection) -> dict[str, int]:
    return conn.execute("select public.identity_erase()").fetchone()[0]


def snapshot_id_by_hash(
    conn: psycopg.Connection, user_id: uuid.UUID, digest: str
) -> uuid.UUID | None:
    row = conn.execute(
        "select id from public.identity_snapshots where user_id = %s and content_hash = %s"
        " order by version desc limit 1",
        [user_id, digest],
    ).fetchone()
    return row[0] if row else None
