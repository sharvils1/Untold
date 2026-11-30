import uuid
from dataclasses import dataclass

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.review.schemas import DiscoveryOut, DiscoverySource, EvidenceOut

_SELECT = """
select d.id, d.attr_id, d.category, d.label, d.value, d.original_label, d.original_value,
       d.basis, d.confidence::float8 as confidence, d.status, d.visibility, d.evidence,
       d.extraction_id, s.provider, s.chunk_index, s.chunk_total, s.created_at as imported_at,
       exists (
         select 1 from public.discoveries o
         where o.user_id = d.user_id and o.extraction_id = d.extraction_id
           and o.attr_id = d.attr_id and o.id <> d.id and o.original_value <> d.original_value
       ) as conflict
from public.discoveries d
join public.source_submissions s on s.id = d.submission_id and s.user_id = d.user_id
"""


@dataclass(frozen=True)
class NewDiscovery:
    attr_id: str
    category: str
    label: str
    value: str
    evidence: list[dict]
    basis: str
    confidence: float


def _out(row: dict) -> DiscoveryOut:
    return DiscoveryOut(
        id=row["id"],
        attr_id=row["attr_id"],
        category=row["category"],
        label=row["label"],
        value=row["value"],
        original_label=row["original_label"],
        original_value=row["original_value"],
        basis=row["basis"],
        confidence=row["confidence"],
        status=row["status"],
        visibility=row["visibility"],
        evidence=[EvidenceOut(**e) for e in row["evidence"]],
        source=DiscoverySource(
            provider=row["provider"],
            extraction_id=row["extraction_id"],
            chunk_index=row["chunk_index"],
            chunk_total=row["chunk_total"],
            imported_at=row["imported_at"],
        ),
        conflict=row["conflict"],
    )


def insert_discoveries(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    submission_id: uuid.UUID,
    extraction_id: uuid.UUID,
    items: list[NewDiscovery],
) -> None:
    """Insert as proposed and private (the database policy also requires it)."""
    with conn.cursor() as cur:
        for d in items:
            cur.execute(
                "insert into public.discoveries (user_id, submission_id, extraction_id, attr_id,"
                " category, label, value, original_label, original_value, evidence, basis,"
                " confidence, status, visibility)"
                " values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'proposed', 'private')",
                [user_id, submission_id, extraction_id, d.attr_id, d.category, d.label, d.value,
                 d.label, d.value, Jsonb(d.evidence), d.basis, d.confidence],
            )  # fmt: skip


def original_values(conn: psycopg.Connection, extraction_id: uuid.UUID) -> dict[str, str]:
    """attr_id -> original value for discoveries already stored for this extraction."""
    rows = conn.execute(
        "select attr_id, original_value from public.discoveries where extraction_id = %s",
        [extraction_id],
    ).fetchall()
    return {r[0]: r[1] for r in rows}


def count_for_extraction(conn: psycopg.Connection, extraction_id: uuid.UUID) -> int:
    row = conn.execute(
        "select count(*) from public.discoveries where extraction_id = %s", [extraction_id]
    ).fetchone()
    return int(row[0])


def list_for_extraction(conn: psycopg.Connection, extraction_id: uuid.UUID) -> list[DiscoveryOut]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            _SELECT + " where d.extraction_id = %s order by s.chunk_index, d.created_at, d.attr_id",
            [extraction_id],
        )
        return [_out(r) for r in cur.fetchall()]


def get(conn: psycopg.Connection, discovery_id: uuid.UUID) -> DiscoveryOut | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_SELECT + " where d.id = %s", [discovery_id])
        row = cur.fetchone()
        return _out(row) if row else None


def update(
    conn: psycopg.Connection, discovery_id: uuid.UUID, label: str, value: str, status: str
) -> bool:
    cur = conn.execute(
        "update public.discoveries set label = %s, value = %s, status = %s where id = %s",
        [label, value, status, discovery_id],
    )
    return cur.rowcount == 1


def status_counts(conn: psycopg.Connection) -> dict[uuid.UUID, dict[str, int]]:
    """extraction_id -> {status: count}, for the caller's own discoveries (RLS)."""
    rows = conn.execute(
        "select extraction_id, status, count(*) from public.discoveries group by 1, 2"
    ).fetchall()
    out: dict[uuid.UUID, dict[str, int]] = {}
    for extraction_id, status, n in rows:
        out.setdefault(extraction_id, {})[status] = int(n)
    return out
