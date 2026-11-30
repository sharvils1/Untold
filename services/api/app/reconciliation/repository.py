"""SQL for reconciliation. Parameterized; the session is already scoped to the caller by RLS, and
every query also filters by user id so a mistake in one layer is not a leak."""

import uuid

import psycopg
from psycopg.rows import dict_row

from app.reconciliation.engine import Group, Observation

_EVIDENCE_BASIS = ("explicit", "mixed", "inferred")


def lock_user(conn: psycopg.Connection, user_id: uuid.UUID) -> None:
    """Serialize reconciliation writes of one user for the rest of the transaction."""
    conn.execute("select pg_advisory_xact_lock(hashtextextended(%s, 7))", [f"recon:{user_id}"])


def eligible_observations(conn: psycopg.Connection, user_id: uuid.UUID) -> list[Observation]:
    """Discoveries that are not rejected. Rejected ones are never reconciled."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select d.id, d.extraction_id, s.provider, d.category, d.attr_id, d.label, d.value,"
            " d.basis, d.confidence::float8 as confidence,"
            " (c.received >= c.total) as complete"
            " from public.discoveries d"
            " join public.source_submissions s on s.id = d.submission_id and s.user_id = d.user_id"
            " join (select user_id, extraction_id, max(chunk_total) as total,"
            "              count(distinct chunk_index) as received"
            "       from public.source_submissions group by user_id, extraction_id) c"
            "   on c.extraction_id = d.extraction_id and c.user_id = d.user_id"
            " where d.user_id = %s and d.status <> 'rejected'",
            [user_id],
        )
        return [
            Observation(
                discovery_id=str(r["id"]),
                extraction_id=str(r["extraction_id"]),
                provider=r["provider"],
                extraction_complete=bool(r["complete"]),
                category=r["category"],
                attr_id=r["attr_id"],
                label=r["label"],
                value=r["value"],
                basis=r["basis"],
                confidence=r["confidence"],
            )
            for r in cur.fetchall()
        ]


def latest_run(conn: psycopg.Connection, user_id: uuid.UUID) -> dict | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, version, algorithm_version, input_fingerprint, source_count,"
            " observation_count, created_at from public.reconciliation_runs"
            " where user_id = %s order by version desc limit 1",
            [user_id],
        )
        return cur.fetchone()


def insert_run(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    version: int,
    algorithm_version: str,
    fingerprint: str,
    source_count: int,
    observation_count: int,
) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "insert into public.reconciliation_runs (user_id, version, algorithm_version,"
            " input_fingerprint, source_count, observation_count) values (%s, %s, %s, %s, %s, %s)"
            " returning id, version, algorithm_version, input_fingerprint, source_count,"
            " observation_count, created_at",
            [user_id, version, algorithm_version, fingerprint, source_count, observation_count],
        )
        return cur.fetchone()


def insert_groups(
    conn: psycopg.Connection, user_id: uuid.UUID, run_id: uuid.UUID, groups: list[Group]
) -> None:
    with conn.cursor() as cur:
        for position, g in enumerate(groups):
            group_id = cur.execute(
                "insert into public.reconciliation_groups (run_id, user_id, position, group_key,"
                " kind, category, pair_id, basis, confidence, independent_providers, ambiguity,"
                " proposed_discovery_id, group_fingerprint)"
                " values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id",
                [run_id, user_id, position, g.group_key, g.kind, g.category, g.pair_id, g.basis,
                 g.confidence, g.independent_providers, list(g.ambiguity),
                 g.proposed_discovery_id, g.group_fingerprint],
            ).fetchone()[0]  # fmt: skip
            for i, claim in enumerate(g.claims):
                cur.execute(
                    "insert into public.reconciliation_members (group_id, user_id, discovery_id,"
                    " position) values (%s, %s, %s, %s)",
                    [group_id, user_id, claim.discovery_id, i],
                )


def run_groups(conn: psycopg.Connection, user_id: uuid.UUID, run_id: uuid.UUID) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, group_key, kind, category, basis, confidence::float8 as confidence,"
            " independent_providers, ambiguity, proposed_discovery_id, group_fingerprint, position"
            " from public.reconciliation_groups where user_id = %s and run_id = %s"
            " order by position",
            [user_id, run_id],
        )
        return cur.fetchall()


def group_by_id(conn: psycopg.Connection, user_id: uuid.UUID, group_id: uuid.UUID) -> dict | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, run_id, group_key, kind, group_fingerprint from"
            " public.reconciliation_groups where user_id = %s and id = %s",
            [user_id, group_id],
        )
        return cur.fetchone()


def members(conn: psycopg.Connection, user_id: uuid.UUID, group_ids: list[uuid.UUID]) -> list[dict]:
    """Members with live discovery content (label, value, status, evidence) and provider."""
    if not group_ids:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select m.group_id, m.position, d.id as discovery_id, d.extraction_id, s.provider,"
            " d.label, d.value, d.basis, d.confidence::float8 as confidence,"
            " d.status as discovery_status, d.evidence"
            " from public.reconciliation_members m"
            " join public.discoveries d on d.id = m.discovery_id and d.user_id = m.user_id"
            " join public.source_submissions s on s.id = d.submission_id and s.user_id = d.user_id"
            " where m.user_id = %s and m.group_id = any(%s) order by m.group_id, m.position",
            [user_id, group_ids],
        )
        return cur.fetchall()


def source_completeness(conn: psycopg.Connection, user_id: uuid.UUID) -> dict[str, bool]:
    rows = conn.execute(
        "select extraction_id, max(chunk_total) <= count(distinct chunk_index)"
        " from public.source_submissions where user_id = %s group by extraction_id",
        [user_id],
    ).fetchall()
    return {str(r[0]): bool(r[1]) for r in rows}


def decisions_for(
    conn: psycopg.Connection, user_id: uuid.UUID, group_keys: list[str]
) -> list[dict]:
    if not group_keys:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, group_key, group_fingerprint, action, chosen_discovery_ids, edited_label,"
            " edited_value, created_at from public.reconciliation_decisions"
            " where user_id = %s and group_key = any(%s) order by id",
            [user_id, group_keys],
        )
        return cur.fetchall()


def insert_decision(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    run_id: uuid.UUID,
    group: dict,
    action: str,
    chosen: list[uuid.UUID],
    member_ids: list[uuid.UUID],
    label: str | None,
    value: str | None,
) -> None:
    conn.execute(
        "insert into public.reconciliation_decisions (user_id, run_id, group_key,"
        " group_fingerprint, action, chosen_discovery_ids, member_ids, edited_label, edited_value)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        [user_id, run_id, group["group_key"], group["group_fingerprint"], action, chosen,
         member_ids, label, value],
    )  # fmt: skip


def lock_members(conn: psycopg.Connection, user_id: uuid.UUID, group_id: uuid.UUID) -> None:
    """Share-lock the member discoveries so a concurrent rejection waits for the caller's commit."""
    conn.execute(
        "select d.id from public.reconciliation_members m"
        " join public.discoveries d on d.id = m.discovery_id and d.user_id = m.user_id"
        " where m.user_id = %s and m.group_id = %s order by d.id for share of d",
        [user_id, group_id],
    ).fetchall()
