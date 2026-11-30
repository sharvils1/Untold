"""Canonical identity use cases (spec 05).

Nothing here runs as a side effect of importing, reviewing or reconciling. Promotion and authoring
are the only ways in, and both are explicit requests. Every mutation takes the per-user lock,
checks the caller's version, and writes one revision with its history rows in the same
transaction. Logs never contain labels, values or evidence.
"""

import uuid
from dataclasses import dataclass

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.identity import repository, snapshot
from app.identity.rules import (
    PROMOTABLE_ACTIONS,
    PUBLIC_ELIGIBLE_SUPPORT,
    Claim,
    GroupInfo,
    derive_status,
    drafts_from_decision,
)
from app.identity.schemas import (
    AttributeDetail,
    AttributeOut,
    AuthorIn,
    ChangeOut,
    EraseResult,
    IdentityView,
    PromotionIn,
    PromotionOut,
    PublicPreview,
    RevisionOut,
    SnapshotOut,
    SnapshotResult,
    SnapshotSummary,
    UpdateIn,
)
from app.identity.sensitive import sensitive_category
from app.identity.serializer import public_view
from app.reconciliation import service as reconciliation
from app.review.service import clean_text


def _text(label: str | None, value: str | None) -> tuple[str, str]:
    label_ = clean_text(label, "Label", 80)
    value_ = clean_text(value, "Value", 400)
    if sensitive_category(label_, value_):
        raise ApiError(
            "sensitive_category",
            "UNTOLD does not keep statements about health, sexuality, religion, politics, "
            "ethnicity, immigration status or precise location.",
            422,
        )
    return label_, value_


def _state(a: AttributeOut) -> dict:
    return {"label": a.label, "value": a.value, "visibility": a.visibility, "status": a.status,
            "version": a.version}  # fmt: skip


def _not_found() -> ApiError:
    return ApiError("not_found", "Attribute not found.", 404)


# ---- reading -------------------------------------------------------------------------------
def get_identity(database: Database, user: AuthUser) -> IdentityView:
    with database.session(user) as conn:
        uid = user.user_id
        everything = repository.list_attributes(conn, uid)
        latest = repository.latest_snapshot(conn, uid)
        revision = repository.current_revision(conn, uid)
    return IdentityView(
        revision=revision,
        attributes=[a for a in everything if a.status != "removed"],
        removed=[a for a in everything if a.status == "removed"],
        latest_snapshot=SnapshotSummary(**latest.model_dump(exclude={"content"}))
        if latest
        else None,
    )


def get_attribute(database: Database, user: AuthUser, attribute_id: uuid.UUID) -> AttributeDetail:
    with database.session(user) as conn:
        attribute = repository.get_attribute(conn, user.user_id, attribute_id)
        if attribute is None:
            raise _not_found()
        return AttributeDetail(
            attribute=attribute,
            sources=repository.attribute_sources(conn, user.user_id, attribute_id),
            history=repository.attribute_history(conn, user.user_id, attribute_id),
        )


def list_revisions(database: Database, user: AuthUser) -> list[RevisionOut]:
    with database.session(user) as conn:
        rows = repository.revisions(conn, user.user_id)
    return [
        RevisionOut(
            revision=r["revision"],
            action=r["action"],
            created_at=r["created_at"],
            changes=[
                ChangeOut(
                    attribute_id=c["attribute_id"],
                    action=c["action"],
                    before=c["before"],
                    after=c["after"],
                )
                for c in r["changes"]
            ],
        )
        for r in rows
    ]


def public_preview(database: Database, user: AuthUser) -> PublicPreview:
    with database.session(user) as conn:
        rows = repository.list_attributes(conn, user.user_id)
    return PublicPreview(attributes=public_view([a.model_dump() for a in rows]))  # type: ignore[arg-type]


# ---- promotion -----------------------------------------------------------------------------
def promote(database: Database, user: AuthUser, body: PromotionIn) -> PromotionOut:
    """Put the outcome of one decision into the identity. Every check runs before any write, and
    the transaction rolls back on any error."""
    uid = user.user_id
    with database.session(user) as conn:
        repository.ensure_and_lock_profile(conn, uid)
        reconciliation.lock_user(conn, uid)
        src = reconciliation.promotion_source(conn, uid, body.group_id)
        if src is None:
            raise ApiError("not_found", "Group not found.", 404)
        if src.stale or src.latest_run_id != body.run_id or src.run_id != body.run_id:
            raise ApiError(
                "stale_run",
                "Your discoveries changed since this comparison. Compare again. Nothing was added.",
                409,
            )
        decision = src.decision
        if decision is None or decision["id"] != body.decision_id:
            raise ApiError(
                "decision_changed",
                "This group was decided again since you opened it. Nothing was added.",
                409,
            )
        if decision["action"] not in PROMOTABLE_ACTIONS:
            raise ApiError(
                "not_promotable", "Only an accepted, edited or kept decision can be added.", 422
            )
        if not body.confirm:
            raise ApiError("confirmation_required", "Confirm that you want to add this.", 422)
        if any(m["discovery_status"] == "rejected" for m in src.members):
            raise ApiError(
                "source_unavailable", "A source of this group has since been rejected.", 422
            )
        if repository.decision_promoted(conn, uid, decision["id"]):
            raise ApiError("already_promoted", "This decision is already in your identity.", 409)
        group = GroupInfo(
            group_key=src.group_key,
            kind=src.kind,
            category=src.category,
            basis=src.basis,
            confidence=src.confidence,
            members=tuple(
                Claim(m["discovery_id"], m["label"], m["value"], m["basis"], m["confidence"])
                for m in src.members
            ),
        )
        edited = decision["edited_label"], decision["edited_value"]
        drafts = drafts_from_decision(
            group, decision["action"], decision["chosen_discovery_ids"], *edited
        )
        for d in drafts:
            _text(d.label, d.value)
            holder = repository.active_key_holder(conn, uid, d.attr_key)
            if holder is not None:
                raise ApiError(
                    "already_in_identity",
                    "This is already in your identity. Edit or remove it first.",
                    409,
                    {"attribute_id": str(holder)},
                )
        ids, changes = [], []
        for d in drafts:
            attribute_id = repository.insert_attribute(
                conn, uid, origin="promoted", draft=d, decision_id=decision["id"],
                run_id=src.run_id, group_key=src.group_key,
            )  # fmt: skip
            repository.insert_sources(conn, uid, attribute_id, d.sources)
            ids.append(attribute_id)
            changes.append((attribute_id, "promote", None,
                            {"label": d.label, "value": d.value, "visibility": "private",
                             "status": "confirmed", "version": 1}))  # fmt: skip
        revision = repository.record_revision(conn, uid, "promote", changes)
        return PromotionOut(
            revision=revision, attributes=repository.list_attributes(conn, uid, ids)
        )


# ---- authoring and editing -----------------------------------------------------------------
def author(database: Database, user: AuthUser, body: AuthorIn) -> AttributeOut:
    label, value = _text(body.label, body.value)
    uid = user.user_id
    with database.session(user) as conn:
        repository.ensure_and_lock_profile(conn, uid)
        attribute_id = repository.insert_attribute(
            conn, uid, origin="authored",
            authored={"category": body.category, "label": label, "value": value},
        )  # fmt: skip
        repository.record_revision(
            conn, uid, "author",
            [(attribute_id, "author", None,
              {"label": label, "value": value, "visibility": "private", "status": "confirmed",
               "version": 1})],
        )  # fmt: skip
        created = repository.get_attribute(conn, uid, attribute_id)
    assert created is not None
    return created


def _lock_and_load(
    conn, user: AuthUser, attribute_id: uuid.UUID, expected_version: int
) -> AttributeOut:
    repository.ensure_and_lock_profile(conn, user.user_id)
    current = repository.get_attribute(conn, user.user_id, attribute_id)
    if current is None:
        raise _not_found()
    if current.version != expected_version:
        raise ApiError(
            "stale_attribute",
            "This changed somewhere else since you opened it. Nothing was saved. Reload to see it.",
            409,
        )
    return current


def _save(conn, user, current: AttributeOut, action: str, label, value, status, visibility):
    if not repository.update_attribute(
        conn, current.id, label, value, status, visibility, current.version + 1
    ):
        raise _not_found()
    updated = repository.get_attribute(conn, user.user_id, current.id)
    assert updated is not None
    repository.record_revision(
        conn, user.user_id, action, [(current.id, action, _state(current), _state(updated))]
    )
    return updated


def update(
    database: Database, user: AuthUser, attribute_id: uuid.UUID, body: UpdateIn
) -> AttributeOut:
    with database.session(user) as conn:
        current = _lock_and_load(conn, user, attribute_id, body.expected_version)
        if current.status == "removed":
            raise ApiError("attribute_removed", "Restore this before changing it.", 422)
        label, value = current.label, current.value
        if body.label is not None or body.value is not None:
            label, value = _text(
                body.label if body.label is not None else current.label,
                body.value if body.value is not None else current.value,
            )
        text_changed = (label, value) != (current.label, current.value)
        visibility = current.visibility
        if text_changed and visibility == "public":
            if body.visibility == "public":
                raise ApiError(
                    "invalid_request", "Save the new wording first, then make it public.", 422
                )
            visibility = "private"  # new wording was never confirmed as public
        if body.visibility is not None and body.visibility != visibility:
            if body.visibility == "public":
                if not body.confirm_public:
                    raise ApiError(
                        "confirmation_required",
                        "Confirm that you want this to be eligible for your public profile.",
                        422,
                    )
                if current.support not in PUBLIC_ELIGIBLE_SUPPORT:
                    raise ApiError(
                        "source_unavailable",
                        "Its source was rejected or deleted, so it cannot be made public.",
                        422,
                    )
            visibility = body.visibility
        if (label, value, visibility) == (current.label, current.value, current.visibility):
            raise ApiError("no_change", "Nothing was changed.", 422)
        status = derive_status(label, value, current.original_label, current.original_value)
        return _save(
            conn, user, current, "edit" if text_changed else "visibility", label, value, status,
            visibility,
        )  # fmt: skip


def remove(database: Database, user: AuthUser, attribute_id: uuid.UUID, version: int):
    with database.session(user) as conn:
        current = _lock_and_load(conn, user, attribute_id, version)
        if current.status == "removed":
            raise ApiError("attribute_removed", "Already removed.", 422)
        return _save(conn, user, current, "remove", current.label, current.value, "removed",
                     "private")  # fmt: skip


def restore(database: Database, user: AuthUser, attribute_id: uuid.UUID, version: int):
    with database.session(user) as conn:
        current = _lock_and_load(conn, user, attribute_id, version)
        if current.status != "removed":
            raise ApiError("not_removed", "This is not removed.", 422)
        if repository.active_key_holder(conn, user.user_id, current.key) is not None:
            raise ApiError(
                "already_in_identity",
                "Something equivalent is already in your identity. Edit or remove it first.",
                409,
            )
        status = derive_status(current.label, current.value, current.original_label,
                               current.original_value)  # fmt: skip
        return _save(conn, user, current, "restore", current.label, current.value, status,
                     "private")  # fmt: skip


# ---- snapshots -----------------------------------------------------------------------------
def list_snapshots(database: Database, user: AuthUser) -> list[SnapshotSummary]:
    with database.session(user) as conn:
        return repository.list_snapshots(conn, user.user_id)


def get_snapshot(database: Database, user: AuthUser, snapshot_id: uuid.UUID) -> SnapshotOut:
    with database.session(user) as conn:
        found = repository.get_snapshot(conn, user.user_id, snapshot_id)
    if found is None:
        raise ApiError("not_found", "Version not found.", 404)
    return found


def save_snapshot(database: Database, user: AuthUser, expected_revision: int) -> SnapshotResult:
    uid = user.user_id
    with database.session(user) as conn:
        revision = repository.ensure_and_lock_profile(conn, uid)
        if expected_revision != revision:
            raise ApiError(
                "stale_identity",
                "Your identity changed since you opened this. Nothing was saved. Reload to see it.",
                409,
            )
        rows = repository.list_attributes(conn, uid)
        content = snapshot.build_content([r.model_dump() | {"attr_key": r.key} for r in rows])
        entries = content["attributes"]
        if not entries:
            raise ApiError("empty_identity", "There is nothing in your identity to save yet.", 422)
        digest = snapshot.content_hash(content)
        latest = repository.latest_snapshot(conn, uid)
        if latest is not None and latest.content_hash == digest:
            return SnapshotResult(status="unchanged", snapshot=latest)
        snapshot_id = repository.insert_snapshot(
            conn, uid, (latest.version if latest else 0) + 1, revision, content, digest,
            len(entries),
        )  # fmt: skip
        created = repository.get_snapshot(conn, uid, snapshot_id)
    assert created is not None
    return SnapshotResult(status="created", snapshot=created)


# ---- read access for other modules (cards, spec 06) ----------------------------------------


@dataclass(frozen=True)
class IdentityState:
    revision: int
    attributes: list[AttributeOut]  # active only
    content_hash: str  # what a snapshot of this state would hash to
    snapshot_id: uuid.UUID | None  # an existing snapshot with that hash, if the user saved one


def identity_state(conn, user_id: uuid.UUID, lock: bool = False) -> IdentityState:
    """The identity as it is now, read inside the caller's transaction. Read-only: with `lock`
    it holds the per-user identity lock (so the revision cannot move) and creates nothing but
    the empty profile row that every identity write already creates."""
    revision = (
        repository.ensure_and_lock_profile(conn, user_id)
        if lock
        else repository.current_revision(conn, user_id)
    )
    rows = repository.list_attributes(conn, user_id)
    content = snapshot.build_content([r.model_dump() | {"attr_key": r.key} for r in rows])
    digest = snapshot.content_hash(content)
    return IdentityState(
        revision=revision,
        attributes=[r for r in rows if r.status != "removed"],
        content_hash=digest,
        snapshot_id=repository.snapshot_id_by_hash(conn, user_id, digest),
    )


# ---- erase ---------------------------------------------------------------------------------
def erase(database: Database, user: AuthUser, confirm: bool) -> EraseResult:
    if not confirm:
        raise ApiError("confirmation_required", "Confirm that you want to erase it all.", 422)
    with database.session(user) as conn:
        return EraseResult(**repository.erase(conn))
