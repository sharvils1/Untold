"""Public profile use cases (spec 09).

Owner functions derive the user from the verified token only. Everything a visitor may see comes
from `public.public_profile_view` and passes through the allowlist serializer. Logs carry event
names, never profile content.
"""

import hashlib
import logging
import uuid
from typing import Any

import psycopg

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.privacy import public_profile as serializer
from app.profiles import publication_repository as repo
from app.profiles.handles import lookup_handle, validate_handle
from app.profiles.publication_schemas import (
    BlockedCard,
    CandidateAvatar,
    CandidateCard,
    ChoicesIn,
    PreviewOut,
    PublishIn,
    StateOut,
)

log = logging.getLogger("app.publication")
NO_STORE = {"Cache-Control": "no-store"}


def _choices(row: dict[str, Any] | None) -> ChoicesIn:
    if row is None:
        return ChoicesIn()
    return ChoicesIn(
        show_display_name=row["show_display_name"],
        show_introduction=row["show_introduction"],
        show_interests=row["show_interests"],
        card_ids=list(row["card_ids"]),
        avatar_id=row["avatar_id"],
    )


def _build_preview(
    conn: psycopg.Connection, user_id: uuid.UUID, choices: ChoicesIn
) -> tuple[dict[str, Any], PreviewOut]:
    raw = repo.preview(conn, choices.cfg())
    shaped = {**raw, "has_avatar": raw.get("avatar_id") is not None}
    body = serializer.build_public_body(shaped, with_published_at=False)
    wanted: list[uuid.UUID] = []
    for entry in raw.get("ineligible_cards", []):
        wanted += [uuid.UUID(i) for i in entry.get("blocked", [])]
    labels = repo.attribute_labels(conn, user_id, wanted)
    blocked = [
        BlockedCard(
            id=entry["id"],
            reason=entry["reason"],
            blocked_labels=sorted({labels[i] for i in entry.get("blocked", []) if i in labels}),
        )
        for entry in raw.get("ineligible_cards", [])
    ]
    notes = []
    if raw.get("introduction") and body["introduction"] is None:
        notes.append("introduction_withheld")
    if choices.show_display_name and not body["display_name"]:
        notes.append("no_display_name")
    if choices.show_introduction and not raw.get("introduction"):
        notes.append("no_introduction")
    handle = raw.get("handle")
    empty = serializer.is_empty(body)
    withheld = {
        "attributes": max(repo.active_attribute_count(conn, user_id) - len(body["attributes"]), 0),
        "cards": max(len(repo.candidate_cards(conn, user_id)) - len(body["cards"]), 0),
    }
    out = PreviewOut(
        handle=handle,
        body=body,
        preview_hash=serializer.content_hash(body),
        empty=empty,
        can_publish=bool(handle) and not empty and not blocked and not raw["avatar_unavailable"],
        blocked_cards=blocked,
        avatar_unavailable=bool(raw["avatar_unavailable"]),
        notes=notes,
        withheld=withheld,
    )
    return raw, out


def _state(conn: psycopg.Connection, user_id: uuid.UUID) -> StateOut:
    row = repo.get_row(conn, user_id)
    choices = _choices(row)
    candidates = repo.candidate_cards(conn, user_id)
    # Eligibility of every card, asked of the same builder that decides what visitors see. Cards
    # beyond the limit are asked in chunks so none is reported publishable by accident.
    blocked: dict[str, list[str]] = {}
    publishable: set[str] = set()
    for start in range(0, len(candidates), serializer.MAX_CARDS):
        chunk = candidates[start : start + serializer.MAX_CARDS]
        ask = ChoicesIn(card_ids=[c["id"] for c in chunk])
        raw = repo.preview(conn, ask.cfg())
        publishable |= {c["id"] for c in raw["cards"]}
        ids = [uuid.UUID(i) for e in raw["ineligible_cards"] for i in e.get("blocked", [])]
        labels = repo.attribute_labels(conn, user_id, ids)
        for e in raw["ineligible_cards"]:
            blocked[e["id"]] = sorted({labels[i] for i in e.get("blocked", []) if i in labels})
    name, has_intro, interest_count = repo.profile_text(conn, user_id)
    handle = row["handle"] if row else None
    return StateOut(
        handle=handle,
        published=bool(row and row["published_at"]),
        published_at=row["published_at"] if row else None,
        revision=row["revision"] if row else None,
        url_path=f"/u/{handle}" if handle else None,
        choices=choices,
        cards=[
            CandidateCard(
                id=c["id"],
                lens=c["lens"],
                title=c["title"],
                publishable=str(c["id"]) in publishable,
                blocked_labels=blocked.get(str(c["id"]), []),
            )
            for c in candidates
        ],
        avatars=[CandidateAvatar(**a) for a in repo.candidate_avatars(conn, user_id)],
        display_name=name,
        has_introduction=has_intro,
        interest_count=interest_count,
    )


# ---- owner ---------------------------------------------------------------------------------
def get_state(database: Database, user: AuthUser) -> StateOut:
    with database.session(user) as conn:
        return _state(conn, user.user_id)


def set_handle(database: Database, user: AuthUser, raw_handle: str) -> StateOut:
    handle = validate_handle(raw_handle)
    uid = user.user_id
    with database.session(user) as conn:
        row = repo.get_row(conn, uid, lock=True)
        if row is not None and row["handle"] == handle:
            return _state(conn, uid)
        if row is not None and row["published_at"] is not None:
            raise ApiError(
                "handle_locked",
                "Unpublish your profile before changing its handle, so shared links never point "
                "at someone else.",
                409,
            )
        try:
            with conn.transaction():  # savepoint: the failure must not poison the request
                if row is None:
                    repo.insert_handle(conn, uid, handle)
                else:
                    repo.update_handle(conn, uid, handle)
        except psycopg.errors.UniqueViolation:
            raise ApiError("handle_taken", "That handle is taken. Choose another.", 409) from None
        except psycopg.errors.CheckViolation:
            raise ApiError(
                "reserved_handle", "That handle is reserved. Choose another.", 422
            ) from None
        return _state(conn, uid)


def preview(database: Database, user: AuthUser, choices: ChoicesIn) -> PreviewOut:
    with database.session(user) as conn:
        return _build_preview(conn, user.user_id, choices)[1]


def publish(database: Database, user: AuthUser, body: PublishIn) -> StateOut:
    if not body.confirm:
        raise ApiError(
            "confirmation_required", "Confirm what will become public before publishing.", 422
        )
    uid = user.user_id
    with database.session(user) as conn:
        row = repo.get_row(conn, uid, lock=True)
        if row is None:
            raise ApiError("handle_required", "Choose a handle first.", 422)
        _, shown = _build_preview(conn, uid, body.choices)
        if shown.blocked_cards:
            raise ApiError(
                "card_not_publishable",
                "A chosen card has statements that are not public. Make them public or choose "
                "another card.",
                422,
                [b.model_dump(mode="json") for b in shown.blocked_cards],
            )
        if shown.avatar_unavailable:
            raise ApiError("avatar_not_publishable", "That avatar is not available.", 422)
        if shown.empty:
            raise ApiError("nothing_to_publish", "There is nothing on the page to show yet.", 422)
        if shown.preview_hash != body.preview_hash:
            raise ApiError(
                "stale_preview",
                "What would be public changed since you looked. Nothing was published. Review "
                "it again.",
                409,
            )
        repo.save_choices(conn, uid, body.choices.cfg(), publish=True)
        state = _state(conn, uid)
    log.info("public_profile_published")
    return state


def unpublish(database: Database, user: AuthUser) -> StateOut:
    with database.session(user) as conn:
        if not repo.unpublish(conn, user.user_id):
            raise ApiError("not_found", "You have not chosen a handle yet.", 404)
        state = _state(conn, user.user_id)
    log.info("public_profile_unpublished")
    return state


# ---- visitors ------------------------------------------------------------------------------
def _not_found() -> ApiError:
    return ApiError("not_found", "Profile not found.", 404, headers=NO_STORE)


def read_public(database: Database, raw_handle: str) -> tuple[dict[str, Any], str]:
    """The public body and its ETag. The same 404 for an unknown, unpublished or invalid handle."""
    handle = lookup_handle(raw_handle)
    if handle is None:
        raise _not_found()
    with database.public_session() as conn:
        raw = repo.public_view(conn, handle)
    if raw is None:
        raise _not_found()
    body = serializer.build_public_body(raw)
    return body, serializer.etag(body)


def read_public_avatar(database: Database, store, raw_handle: str) -> tuple[bytes, str, str]:
    """(bytes, mime, etag) of the published avatar, streamed from private storage."""
    handle = lookup_handle(raw_handle)
    if handle is None:
        raise _not_found()
    with database.public_session() as conn:
        found = repo.public_avatar(conn, handle)
    if found is None or store is None:
        raise _not_found()
    path, mime = found
    try:
        data = store.get(path)
    except Exception:  # noqa: BLE001 - storage detail must not reach visitors
        raise _not_found() from None
    return data, mime, f'"{hashlib.sha256(path.encode()).hexdigest()[:32]}"'
