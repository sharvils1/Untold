"""Orphaned private media cleanup (spec 07 hardening).

Every avatar row that is deleted leaves a tombstone for its storage object (migration 0011), by any
path: an API delete, an identity erase, an account deletion by Supabase Auth, or a direct delete. A
tombstone is removed only after the object is confirmed gone. This job deletes the objects of any
tombstone left behind, and is safe to run again and again.

    cd services/api && uv run python -m app.imagegen.maintenance

Run it on a schedule (for example every 10 minutes) and alert on a non-zero exit code. It needs the
same environment as the API (DATABASE_URL, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY). It prints
counts only, never object names.
"""

import logging
import sys
import uuid
from dataclasses import dataclass

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.imagegen.storage import ImageStore, StorageError

log = logging.getLogger("app.imagegen")
MAINTENANCE_USER = AuthUser(user_id=uuid.UUID(int=0))  # the nil id: no real account has it
BATCH = 100


@dataclass(frozen=True)
class Report:
    deleted: int
    failed: int
    remaining: int


def purge_orphans(database: Database, store: ImageStore, max_batches: int = 50) -> Report:
    deleted = failed = 0
    for _ in range(max_batches):
        with database.session(MAINTENANCE_USER) as conn:
            rows = conn.execute("select public.media_tombstones_pending(%s)", [BATCH])
            paths = [r[0] for r in rows]
        if not paths:
            break
        done: list[str] = []
        bad: list[str] = []
        for path in paths:
            try:
                store.delete(path)  # a missing object counts as deleted
                done.append(path)
            except StorageError:
                bad.append(path)
        with database.session(MAINTENANCE_USER) as conn:
            if done:
                conn.execute("select public.media_tombstones_ack(%s)", [done])
            if bad:
                conn.execute("select public.media_tombstones_failed(%s)", [bad])
        deleted += len(done)
        failed += len(bad)
        if not done:  # nothing progressed; do not spin on the same failing batch
            break
    with database.session(MAINTENANCE_USER) as conn:
        remaining = len(
            [r for r in conn.execute("select public.media_tombstones_pending(%s)", [500])]
        )
    log.info("orphan media purge deleted=%d failed=%d remaining=%d", deleted, failed, remaining)
    return Report(deleted, failed, remaining)


def main() -> int:
    from app.config import get_database_settings
    from app.imagegen.dependency import build_context

    ai = build_context()
    if ai.store is None:
        print("storage is not configured: nothing can be deleted", file=sys.stderr)
        return 2
    database = Database(get_database_settings())
    try:
        report = purge_orphans(database, ai.store)
    finally:
        database.close()
    print(f"deleted={report.deleted} failed={report.failed} remaining={report.remaining}")
    return 1 if report.failed or report.remaining else 0


if __name__ == "__main__":
    sys.exit(main())
