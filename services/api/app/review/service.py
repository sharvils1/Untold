import re
import uuid

import psycopg

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.privacy.secrets import contains_secret
from app.review import repository
from app.review.repository import NewDiscovery
from app.review.schemas import DecisionIn, DiscoveryOut

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_SPOOFING = re.compile("[\u00a0\u1680\u2000-\u200f\u2028-\u202f\u205f-\u206f\u3000\ufeff]")

# Functions taking a connection run inside the caller's request transaction (same module family).


def add_discoveries(
    conn: psycopg.Connection,
    user_id: uuid.UUID,
    submission_id: uuid.UUID,
    extraction_id: uuid.UUID,
    items: list[NewDiscovery],
) -> None:
    repository.insert_discoveries(conn, user_id, submission_id, extraction_id, items)


def existing_values(conn: psycopg.Connection, extraction_id: uuid.UUID) -> dict[str, str]:
    return repository.original_values(conn, extraction_id)


def count_for_extraction(conn: psycopg.Connection, extraction_id: uuid.UUID) -> int:
    return repository.count_for_extraction(conn, extraction_id)


def list_for_extraction(conn: psycopg.Connection, extraction_id: uuid.UUID) -> list[DiscoveryOut]:
    return repository.list_for_extraction(conn, extraction_id)


def status_counts(conn: psycopg.Connection) -> dict[uuid.UUID, dict[str, int]]:
    return repository.status_counts(conn)


def _clean(text: str | None, label: str, max_len: int) -> str:
    v = (text or "").strip()
    if not v:
        raise ApiError("invalid_request", f"{label} must not be empty.", 422)
    if len(v) > max_len:
        raise ApiError("invalid_request", f"{label} must be at most {max_len} characters.", 422)
    if _CONTROL.search(v) or _SPOOFING.search(v):
        raise ApiError("invalid_request", f"{label} must be one line of plain text.", 422)
    if contains_secret(v):
        raise ApiError("secret_detected", f"{label} looks like it contains a credential.", 422)
    return v


def decide(
    database: Database, user: AuthUser, discovery_id: uuid.UUID, decision: DecisionIn
) -> DiscoveryOut:
    """Apply one user decision. Only the owner's own discoveries are visible to the session, so
    another user's id is indistinguishable from a missing one (404)."""
    with database.session(user) as conn:
        current = repository.get(conn, discovery_id)
        if current is None:
            raise ApiError("not_found", "Discovery not found.", 404)
        label, value, status = current.label, current.value, current.status
        if decision.action == "edit":
            label = _clean(decision.label, "Label", 80)
            value = _clean(decision.value, "Value", 400)
            if (label, value) == (current.label, current.value):
                raise ApiError("no_change", "Nothing was changed.", 422)
            status = "edited"
        elif decision.action == "confirm":
            changed = (label, value) != (current.original_label, current.original_value)
            status = "edited" if changed else "confirmed"
        else:
            status = "rejected"
        if (label, value, status) != (current.label, current.value, current.status):
            if not repository.update(conn, discovery_id, label, value, status):
                raise ApiError("not_found", "Discovery not found.", 404)
        updated = repository.get(conn, discovery_id)
    assert updated is not None
    return updated


def clean_text(text: str | None, label: str, max_len: int) -> str:
    """One line of plain text, bounded, with no credential. Shared with reconciliation edits."""
    return _clean(text, label, max_len)
