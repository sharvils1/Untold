"""Importing a pasted response: parse, validate, protect, store, assemble chunks.

Order of checks is deliberate: cheap and privacy-critical checks first (credentials), then
structure, then ownership and chunk rules against the database, and only then any write. Nothing is
logged from the pasted text or the parsed document.
"""

import re
import uuid
from datetime import datetime

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.extraction import repository
from app.extraction.parser import ParseError, extract_json
from app.extraction.schemas import (
    DeleteResult,
    ExtractionReview,
    ExtractionStatus,
    ExtractionSummary,
    ImportIn,
    ImportResult,
    ImportWarning,
)
from app.identity.sensitive import sensitive_category
from app.identity.validation import MAX_DEPTH, classify_basis, depth, validate_document
from app.privacy.secrets import contains_secret, document_contains_secret
from app.review import service as review
from app.review.repository import NewDiscovery

MAX_ATTRIBUTES_PER_EXTRACTION = 60
_STATUS_FOR_PARSE = {"empty": 422, "too_deep": 422}


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def chunk_status(
    extraction_id: uuid.UUID, provider: str, total: int, received: list[int]
) -> ExtractionStatus:
    have = sorted(set(received))
    missing = [i for i in range(1, total + 1) if i not in have]
    return ExtractionStatus(
        extraction_id=extraction_id,
        provider=provider,
        total=total,
        received=have,
        missing=missing,
        complete=not missing,
    )


def _parse(text: str) -> dict:
    if contains_secret(text):
        raise ApiError(
            "secret_detected",
            "What you pasted looks like it contains a credential, such as a key, token or "
            "password. Nothing was saved. Remove it and paste again.",
            422,
        )
    parsed = extract_json(text)
    if isinstance(parsed, ParseError):
        raise ApiError(
            parsed.code if parsed.code != "empty" else "empty_input", parsed.message, 422
        )
    if depth(parsed) > MAX_DEPTH:
        raise ApiError("too_deep", "The pasted JSON is nested too deeply.", 422)
    if document_contains_secret(parsed):
        raise ApiError(
            "secret_detected",
            "The response contains something that looks like a credential. Nothing was saved.",
            422,
        )
    return parsed


def _sanitise(document: dict) -> tuple[dict, list[ImportWarning]]:
    """Override claimed defaults and drop sensitive attributes. Returns the document to store."""
    warnings: list[ImportWarning] = []
    kept = []
    overridden = False
    for attr in document["attributes"]:
        category = sensitive_category(attr["label"], attr["value"])
        if category:
            warnings.append(
                ImportWarning(
                    code="dropped_sensitive",
                    attribute_id=attr["id"],
                    message=f"Left out: it touches a private topic ({category.replace('_', ' ')}).",
                )
            )
            continue
        if attr["status"] != "proposed" or attr["visibility"] != "private":
            overridden = True
            attr = {**attr, "status": "proposed", "visibility": "private"}
        kept.append(attr)
    if overridden:
        warnings.append(
            ImportWarning(
                code="defaults_overridden",
                message="The response claimed statuses or visibility. Everything starts as "
                "proposed and private.",
            )
        )
    return {**document, "attributes": kept}, warnings


def import_response(database: Database, user: AuthUser, body: ImportIn) -> ImportResult:
    parsed = _parse(body.text)
    issues = validate_document(parsed)
    if issues:
        raise ApiError(
            "invalid_document",
            "The response does not match the UNTOLD format. Fix the items below or ask the "
            "assistant to try again.",
            422,
            [{"path": i.path, "message": i.message} for i in issues],
        )
    source = parsed["source"]
    provider = body.provider.value
    if source["provider"] != provider:
        raise ApiError(
            "provider_mismatch",
            f"You are importing for {provider}, but the response says it came from "
            f"{source['provider']}.",
            422,
        )
    chunk = source.get("chunk") or {"index": 1, "total": 1}
    index, total = chunk["index"], chunk["total"]
    extraction_id = uuid.UUID(source["extraction_id"])
    sha = repository.canonical_sha256(parsed)
    stored, warnings = _sanitise(parsed)

    with database.session(user) as conn:
        issued = repository.get_issued(conn, extraction_id)
        if issued is None:
            raise ApiError(
                "unknown_extraction",
                "This response belongs to a prompt this mirror did not issue to you. Copy a fresh "
                "prompt and use its extraction ID.",
                422,
            )
        if issued["provider"] != provider:
            raise ApiError(
                "provider_mismatch",
                f"That prompt was issued for {issued['provider']}, not {provider}.",
                422,
            )
        existing = repository.chunk_rows(conn, extraction_id)
        for row in existing:
            if row["chunk_index"] == index:
                if row["payload_sha256"] == sha:
                    status = chunk_status(
                        extraction_id,
                        provider,
                        row["chunk_total"],
                        [r["chunk_index"] for r in existing],
                    )
                    return ImportResult(
                        status="already_imported",
                        submission_id=row["id"],
                        chunk_index=index,
                        extraction=status,
                        discoveries_added=0,
                        warnings=[],
                    )
                raise ApiError(
                    "chunk_conflict",
                    f"Part {index} was already imported with different content. Nothing was "
                    "changed. Imports are never silently replaced.",
                    409,
                )
        if existing and existing[0]["chunk_total"] != total:
            raise ApiError(
                "chunk_total_mismatch",
                f"Earlier parts said there are {existing[0]['chunk_total']} parts, but this one "
                f"says {total}.",
                422,
            )

        known = review.existing_values(conn, extraction_id)
        fresh: list[NewDiscovery] = []
        for attr in stored["attributes"]:
            if attr["id"] in known and _norm(known[attr["id"]]) == _norm(attr["value"]):
                warnings.append(
                    ImportWarning(
                        code="repeated_attribute",
                        attribute_id=attr["id"],
                        message="Already imported from another part, so it was not added twice.",
                    )
                )
                continue
            fresh.append(
                NewDiscovery(
                    attr_id=attr["id"],
                    category=attr["category"],
                    label=attr["label"].strip(),
                    value=attr["value"].strip(),
                    evidence=attr["evidence"],
                    basis=classify_basis(attr["evidence"]),
                    confidence=float(attr["confidence"]),
                )
            )
        if (
            review.count_for_extraction(conn, extraction_id) + len(fresh)
            > MAX_ATTRIBUTES_PER_EXTRACTION
        ):
            raise ApiError(
                "too_many_attributes",
                f"An extraction can hold at most {MAX_ATTRIBUTES_PER_EXTRACTION} discoveries.",
                422,
            )

        submission_id = repository.insert_submission(
            conn,
            user.user_id,
            extraction_id,
            provider,
            index,
            total,
            parsed["schema_version"],
            datetime.fromisoformat(source["generated_at"]),
            stored,
            sha,
        )
        if submission_id is None:  # a concurrent identical request won the race
            rows = repository.chunk_rows(conn, extraction_id)
            winner = next(r for r in rows if r["chunk_index"] == index)
            if winner["payload_sha256"] != sha:
                raise ApiError("chunk_conflict", f"Part {index} was already imported.", 409)
            return ImportResult(
                status="already_imported",
                submission_id=winner["id"],
                chunk_index=index,
                extraction=chunk_status(
                    extraction_id, provider, total, [r["chunk_index"] for r in rows]
                ),
                discoveries_added=0,
                warnings=[],
            )
        review.add_discoveries(conn, user.user_id, submission_id, extraction_id, fresh)
        received = [r["chunk_index"] for r in existing] + [index]
    return ImportResult(
        status="imported",
        submission_id=submission_id,
        chunk_index=index,
        extraction=chunk_status(extraction_id, provider, total, received),
        discoveries_added=len(fresh),
        warnings=warnings,
    )


def list_imports(database: Database, user: AuthUser) -> list[ExtractionSummary]:
    with database.session(user) as conn:
        rows = repository.list_extractions(conn)
        counts = review.status_counts(conn)
    out = []
    for r in rows:
        base = chunk_status(r["extraction_id"], r["provider"], r["total"], r["received"])
        out.append(
            ExtractionSummary(
                **base.model_dump(),
                first_imported_at=r["first_imported_at"],
                last_imported_at=r["last_imported_at"],
                discovery_counts=counts.get(r["extraction_id"], {}),
            )
        )
    return out


def get_import(database: Database, user: AuthUser, extraction_id: uuid.UUID) -> ExtractionReview:
    with database.session(user) as conn:
        rows = repository.chunk_rows(conn, extraction_id)
        if not rows:
            raise ApiError("not_found", "Import not found.", 404)
        issued = repository.get_issued(conn, extraction_id)
        discoveries = review.list_for_extraction(conn, extraction_id)
    unknowns: list[str] = []
    for r in rows:
        for u in r["document"].get("unknowns", []):
            if u not in unknowns:
                unknowns.append(u)
    provider = issued["provider"] if issued else discoveries[0].source.provider
    return ExtractionReview(
        extraction=chunk_status(
            extraction_id, provider, rows[0]["chunk_total"], [r["chunk_index"] for r in rows]
        ),
        discoveries=discoveries,
        unknowns=unknowns,
    )


def delete_import(database: Database, user: AuthUser, extraction_id: uuid.UUID) -> DeleteResult:
    """Hard-delete one of the caller's imports with its chunks and discoveries (spec 03, 3.8).

    Row-level security hides other users' rows, so another user's id and an id already deleted both
    look the same: 404. Counts are taken inside the transaction before the delete."""
    with database.session(user) as conn:
        submissions = len(repository.chunk_rows(conn, extraction_id))
        discoveries = review.count_for_extraction(conn, extraction_id)
        if not repository.delete_request(conn, extraction_id):
            raise ApiError("not_found", "Import not found.", 404)
    return DeleteResult(
        extraction_id=extraction_id,
        submissions_deleted=submissions,
        discoveries_deleted=discoveries,
    )
