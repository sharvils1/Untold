import hashlib
import json
import uuid
from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def canonical_sha256(document: Any) -> str:
    """Hash of the parsed document, independent of whitespace and key order."""
    raw = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def record_issued(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    extraction_id: uuid.UUID,
    provider: str,
    prompt_version: str,
) -> None:
    conn.execute(
        "insert into public.extraction_requests (id, user_id, provider, prompt_version)"
        " values (%s, %s, %s, %s)",
        [extraction_id, user_id, provider, prompt_version],
    )


def get_issued(conn: psycopg.Connection, extraction_id: uuid.UUID) -> dict | None:
    """The caller's own issued prompt (row-level security hides everyone else's)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, provider, issued_at from public.extraction_requests where id = %s",
            [extraction_id],
        )
        return cur.fetchone()


def chunk_rows(conn: psycopg.Connection, extraction_id: uuid.UUID) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select id, chunk_index, chunk_total, payload_sha256, created_at, document"
            " from public.source_submissions where extraction_id = %s order by chunk_index",
            [extraction_id],
        )
        return cur.fetchall()


def insert_submission(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    extraction_id: uuid.UUID,
    provider: str,
    chunk_index: int,
    chunk_total: int,
    schema_version: str,
    generated_at: datetime,
    document: dict,
    sha256: str,
) -> uuid.UUID | None:
    """Insert one chunk. Returns None when that chunk already exists (concurrent retry)."""
    row = conn.execute(
        "insert into public.source_submissions (user_id, extraction_id, provider, chunk_index,"
        " chunk_total, schema_version, source_generated_at, document, payload_sha256)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
        " on conflict (user_id, extraction_id, chunk_index) do nothing returning id",
        [user_id, extraction_id, provider, chunk_index, chunk_total, schema_version,
         generated_at, Jsonb(document), sha256],
    ).fetchone()  # fmt: skip
    return row[0] if row else None


def list_extractions(conn: psycopg.Connection) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select extraction_id, min(provider) as provider, max(chunk_total) as total,"
            " array_agg(chunk_index order by chunk_index) as received,"
            " min(created_at) as first_imported_at, max(created_at) as last_imported_at"
            " from public.source_submissions group by extraction_id"
            " order by max(created_at) desc limit 100"
        )
        return cur.fetchall()


def delete_request(conn: psycopg.Connection, extraction_id: uuid.UUID) -> bool:
    """Hard-delete the caller's extraction request. Row-level security limits this to the owner.
    The foreign keys cascade to its submissions and their discoveries in the same statement."""
    cur = conn.execute("delete from public.extraction_requests where id = %s", [extraction_id])
    return cur.rowcount == 1
