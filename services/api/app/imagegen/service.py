"""Avatar generation and lifecycle (spec 07 sections C to E).

Generation starts only from `start`, which needs the confirmed prompt hash. The provider call runs
after the response, with no database connection held. Prompts and photos are never logged; the
photo is held in memory for the one call and dropped.
"""

import hashlib
import logging
import uuid
from typing import Any

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.imagegen import limits, photo, prompt, repository
from app.imagegen.dependency import AIContext
from app.imagegen.provider import MESSAGES, ProviderError
from app.imagegen.schemas import (
    AvatarList,
    AvatarOut,
    AvatarPreviewOut,
    Consent,
    DeleteOut,
    QuotaOut,
    SpecIn,
)
from app.imagegen.storage import StorageError

log = logging.getLogger("app.imagegen")

EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
ERROR_MESSAGES = MESSAGES | {
    "storage_failed": "The picture was made but could not be stored. Try again.",
    "timed_out": "This took too long and was stopped. Nothing was kept.",
    "internal_error": "Something went wrong while making the picture. Nothing was kept.",
}


def _quota(snap: dict[str, limits.Quota]) -> dict[str, QuotaOut]:
    return {k: QuotaOut(limit=q.limit, used=q.used, left=q.left) for k, q in snap.items()}


def _out(row: dict[str, Any]) -> AvatarOut:
    code = row["error_code"]
    return AvatarOut(
        id=row["id"], status=row["status"], spec=row["spec"], used_photo=row["used_photo"],
        model=row["model"], size=row["size"], quality=row["quality"], selected=row["selected"],
        has_image=row["storage_path"] is not None, mime=row["mime"], bytes=row["bytes"],
        usage=row["usage"], attempts=row["attempts"], error_code=code,
        error_message=ERROR_MESSAGES.get(code, ERROR_MESSAGES["internal_error"]) if code else None,
        can_regenerate=row["status"] != "pending" and not row["used_photo"],
        created_at=row["created_at"], finished_at=row["finished_at"],
    )  # fmt: skip


def _spec(body: SpecIn) -> dict[str, str]:
    try:
        return prompt.validate_spec(body.model_dump())
    except prompt.SpecError as e:
        raise ApiError("invalid_spec", str(e), 422) from None


def _not_found() -> ApiError:
    return ApiError("not_found", "Avatar not found.", 404)


def _require_image(ai: AIContext) -> None:
    if not ai.image_available or ai.provider is None or ai.store is None:
        raise ApiError("not_configured", "Avatar generation is not set up on this server.", 503)


def _safety_id(uid: uuid.UUID) -> str:
    """A stable, one-way identifier for the provider's abuse monitoring (never the user id)."""
    return hashlib.sha256(f"untold-avatar:{uid}".encode()).hexdigest()[:32]


# ---- preview --------------------------------------------------------------------------------


def preview(database: Database, user: AuthUser, ai: AIContext, body: SpecIn) -> AvatarPreviewOut:
    spec = _spec(body)
    with database.session(user) as conn:
        repository.expire_pending(conn, user.user_id)
        snap = limits.snapshot(conn, user.user_id, "image", ai.settings)
        _, kept = repository.counts(conn, user.user_id)
    photo_mode = spec["mode"] == "photo"
    return AvatarPreviewOut(
        prompt=prompt.build_prompt(spec),
        spec=spec,
        prompt_hash=prompt.prompt_hash(spec),
        sends_photo=photo_mode,
        consent=Consent(version=prompt.CONSENT_VERSION, text=prompt.CONSENT_TEXT)
        if photo_mode else None,
        provider=getattr(ai.provider, "name", "none"),
        model=ai.settings.openai_image_model if ai.image_available else None,
        size=ai.settings.ai_image_size,
        quality=ai.settings.ai_image_quality,
        available=ai.image_available,
        quota=_quota(snap),
        kept=kept,
        max_avatars=ai.settings.ai_max_avatars,
    )  # fmt: skip


# ---- start ----------------------------------------------------------------------------------


def start(
    database: Database,
    user: AuthUser,
    ai: AIContext,
    spec_in: dict[str, str],
    confirmed_hash: str,
    photo_data: bytes | None,
    photo_consent: bool,
    consent_version: str | None,
) -> tuple[AvatarOut, dict[str, Any]]:
    """Validate, reserve and record a pending avatar. Returns it and the job for `run`."""
    _require_image(ai)
    provider = ai.provider
    assert provider is not None and provider.image_model is not None
    uid = user.user_id
    try:
        spec = prompt.validate_spec(spec_in)
    except prompt.SpecError as e:
        raise ApiError("invalid_spec", str(e), 422) from None
    if prompt.prompt_hash(spec) != confirmed_hash:
        raise ApiError(
            "payload_changed",
            "What would be sent is not what you confirmed. Nothing was sent. Look again.",
            409,
        )
    used_photo = spec["mode"] == "photo"
    photo_png: bytes | None = None
    if used_photo:
        if not photo_consent or consent_version != prompt.CONSENT_VERSION:
            raise ApiError(
                "consent_required", "Photo stylising needs your explicit, current consent.", 422
            )
        if not photo_data:
            raise ApiError("photo_required", "Choose a photo to stylise.", 422)
        photo_png = photo.prepare(photo_data)
    elif photo_data:
        raise ApiError("photo_not_expected", "This style does not use a photo.", 422)
    s = ai.settings
    with database.session(user) as conn:
        limits.lock(conn, uid)
        repository.expire_pending(conn, uid)
        pending, kept = repository.counts(conn, uid)
        if pending:
            raise ApiError(
                "generation_in_progress", "One picture is already being made. Wait for it.", 409
            )
        if kept >= s.ai_max_avatars:
            raise ApiError(
                "avatar_limit", "You have as many avatars as the studio can hold. Delete one.", 409
            )
        reservation = limits.reserve(conn, uid, "image", provider.image_model, s)
        avatar_id = repository.insert_pending(
            conn, uid, spec=spec, prompt_hash=confirmed_hash, used_photo=used_photo,
            consent_version=prompt.CONSENT_VERSION if used_photo else None,
            provider=provider.name, model=provider.image_model, size=s.ai_image_size,
            quality=s.ai_image_quality,
        )  # fmt: skip
        row = repository.get(conn, uid, avatar_id)
    assert row is not None
    log.info("avatar started id=%s mode=%s", avatar_id, spec["mode"])
    job = {"avatar_id": avatar_id, "usage": reservation, "spec": spec, "photo": photo_png}
    return _out(row), job


def run(database: Database, user: AuthUser, ai: AIContext, job: dict[str, Any]) -> None:
    """The provider call and storage. Runs after the response; never raises."""
    uid, avatar_id, reservation = user.user_id, job["avatar_id"], job["usage"]
    provider, store, s = ai.provider, ai.store, ai.settings
    code, request_id, attempts, result, path = None, None, 0, None, ""
    try:
        assert provider is not None and store is not None
        text = prompt.build_prompt(job["spec"])
        if job["photo"] is not None:
            result = provider.edit_image(
                text, job["photo"], s.ai_image_size, s.ai_image_quality, _safety_id(uid)
            )
        else:
            result = provider.generate_image(
                text, s.ai_image_size, s.ai_image_quality, _safety_id(uid)
            )
        job["photo"] = None  # the photo is gone once the provider has answered
        request_id, attempts = result.request_id, result.attempts
        path = f"{uid}/{avatar_id}.{EXT[result.mime]}"
        try:
            store.put(path, result.data, result.mime)
        except StorageError:
            code = "storage_failed"
    except ProviderError as e:
        code, request_id, attempts = e.code, e.request_id, e.attempts
    except Exception as e:  # never let a background task die silently
        code = "internal_error"
        log.error("avatar job crashed id=%s type=%s", avatar_id, type(e).__name__)
    finally:
        job["photo"] = None
    try:
        with database.session(user) as conn:
            if code is None and result is not None:
                repository.mark_succeeded(
                    conn, uid, avatar_id, storage_path=path, mime=result.mime,
                    size_bytes=len(result.data), request_id=request_id, usage=result.usage,
                    attempts=attempts,
                )  # fmt: skip
                limits.finish(conn, reservation, "succeeded")
            else:
                repository.mark_failed(
                    conn, uid, avatar_id, error_code=code or "internal_error",
                    request_id=request_id, attempts=attempts,
                )  # fmt: skip
                # An image that was made but not stored was still produced (and billed).
                produced = code == "storage_failed"
                limits.finish(conn, reservation, "succeeded" if produced else
                              "failed" if code == "invalid_output" else "released")  # fmt: skip
        log.info("avatar finished id=%s outcome=%s", avatar_id, code or "succeeded")
    except Exception as e:
        log.error("avatar result not saved id=%s type=%s", avatar_id, type(e).__name__)


def regenerate_spec(database: Database, user: AuthUser, avatar_id: uuid.UUID) -> dict[str, str]:
    with database.session(user) as conn:
        row = repository.get(conn, user.user_id, avatar_id)
    if row is None:
        raise _not_found()
    if row["used_photo"]:
        raise ApiError(
            "photo_required",
            "Photos are not kept. Choose the photo again to make another picture.",
            422,
        )
    return {k: str(row["spec"][k]) for k in prompt.ALL_KEYS if row["spec"].get(k)}


# ---- reading --------------------------------------------------------------------------------


def list_avatars(database: Database, user: AuthUser, ai: AIContext) -> AvatarList:
    with database.session(user) as conn:
        repository.expire_pending(conn, user.user_id)
        rows = repository.list_all(conn, user.user_id)
        snap = limits.snapshot(conn, user.user_id, "image", ai.settings)
    selected = next((r["id"] for r in rows if r["selected"]), None)
    return AvatarList(
        avatars=[_out(r) for r in rows], selected_id=selected,
        max_avatars=ai.settings.ai_max_avatars, quota=_quota(snap),
    )  # fmt: skip


def get_avatar(database: Database, user: AuthUser, avatar_id: uuid.UUID) -> AvatarOut:
    with database.session(user) as conn:
        repository.expire_pending(conn, user.user_id)
        row = repository.get(conn, user.user_id, avatar_id)
    if row is None:
        raise _not_found()
    return _out(row)


def read_image(
    database: Database, user: AuthUser, ai: AIContext, avatar_id: uuid.UUID
) -> tuple[bytes, str]:
    with database.session(user) as conn:
        row = repository.get(conn, user.user_id, avatar_id)
    if row is None or row["storage_path"] is None:
        raise _not_found()
    if ai.store is None:
        raise ApiError("storage_failed", "Image storage is not available.", 502)
    try:
        return ai.store.get(row["storage_path"]), row["mime"]
    except StorageError:
        raise ApiError("storage_failed", "The picture could not be read. Try again.", 502) from None


# ---- lifecycle ------------------------------------------------------------------------------


def select(database: Database, user: AuthUser, avatar_id: uuid.UUID) -> AvatarOut:
    uid = user.user_id
    with database.session(user) as conn:
        limits.lock(conn, uid)
        row = repository.get(conn, uid, avatar_id, lock=True)
        if row is None:
            raise _not_found()
        if row["status"] != "succeeded":
            raise ApiError("not_ready", "Only a finished picture can be selected.", 409)
        repository.select_only(conn, uid, avatar_id)
        saved = repository.get(conn, uid, avatar_id)
    assert saved is not None
    return _out(saved)


def delete(database: Database, user: AuthUser, ai: AIContext, avatar_id: uuid.UUID) -> DeleteOut:
    """Delete the stored object first, then the row. If the object cannot be deleted the row
    stays so the user can retry and no orphan is left behind."""
    uid = user.user_id
    with database.session(user) as conn:
        repository.expire_pending(conn, uid)
        row = repository.get(conn, uid, avatar_id, lock=True)
        if row is None:
            raise _not_found()
        if row["status"] == "pending":
            raise ApiError("generation_in_progress", "Wait for this picture to finish.", 409)
        if row["storage_path"] is not None:
            if ai.store is None:
                raise ApiError("storage_failed", "Image storage is not available.", 502)
            try:
                ai.store.delete(row["storage_path"])
            except StorageError:
                raise ApiError(
                    "storage_failed", "The picture could not be deleted. Nothing was changed.", 502
                ) from None
        repository.delete(conn, uid, avatar_id)
        # The object is gone and so is the row: the tombstone the delete trigger wrote can go too.
        repository.ack_tombstones(conn, [row["storage_path"]] if row["storage_path"] else [])
    return DeleteOut(deleted=True)


def purge_storage(user: AuthUser, ai: AIContext) -> list[str]:
    """Delete every stored object of the user and return their paths. Called before the identity is
    erased: if it fails, the erase stops and nothing is deleted. Safe to repeat."""
    if ai.store is None:
        return []
    try:
        return ai.store.delete_prefix(str(user.user_id))
    except StorageError:
        raise ApiError(
            "storage_failed",
            "Your pictures could not be deleted, so nothing was erased. Try again.",
            502,
        ) from None


def confirm_deleted(database: Database, user: AuthUser, paths: list[str]) -> None:
    """After an erase: clear the tombstones of objects that were just deleted. A failure here only
    leaves tombstones for the maintenance job to clear; it never leaves an unrecorded object."""
    try:
        with database.session(user) as conn:
            repository.ack_tombstones(conn, paths)
    except Exception as e:
        log.warning("tombstones not cleared type=%s", type(e).__name__)
