import uuid
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel
from starlette.formparsers import MultiPartParser

from app.auth.dependency import current_user
from app.auth.verifier import AuthUser
from app.db.dependency import get_database
from app.db.pool import Database
from app.errors import ApiError
from app.imagegen import limits, photo, prompt, service
from app.imagegen.dependency import AIContext, get_ai
from app.imagegen.schemas import (
    AvatarList,
    AvatarOut,
    AvatarPreviewOut,
    DeleteOut,
    RegenerateIn,
    SpecIn,
)

# Keep an uploaded photo in memory (not a temporary file) up to a little above the 4 MB limit.
MultiPartParser.spool_max_size = photo.MAX_BYTES + 1024 * 1024
MAX_UPLOAD = photo.MAX_BYTES + 512 * 1024  # the whole multipart body, with its fields

router = APIRouter(prefix="/api/ai", tags=["ai"])
avatars = APIRouter(prefix="/api/avatars", tags=["avatars"])
CurrentUser = Annotated[AuthUser, Depends(current_user)]
Db = Annotated[Database, Depends(get_database)]
Ai = Annotated[AIContext, Depends(get_ai)]


class Feature(BaseModel):
    available: bool
    reason: str | None  # `not_configured` when it is off
    quota: dict[str, dict[str, int | None]]


class StatusOut(BaseModel):
    text: Feature
    image: Feature
    max_avatars: int
    photo_consent_version: str


def _quota(snap: dict[str, limits.Quota]) -> dict[str, dict[str, int | None]]:
    return {k: {"limit": q.limit, "used": q.used, "left": q.left} for k, q in snap.items()}


@router.get("/status", response_model=StatusOut)
def ai_status(user: CurrentUser, database: Db, ai: Ai) -> Any:
    """What AI features this server offers the caller. Calls no provider; shows no key or secret."""
    with database.session(user) as conn:
        text = limits.snapshot(conn, user.user_id, "text", ai.settings)
        image = limits.snapshot(conn, user.user_id, "image", ai.settings)
    return StatusOut(
        text=Feature(
            available=ai.text_available,
            reason=None if ai.text_available else "not_configured",
            quota=_quota(text),
        ),
        image=Feature(
            available=ai.image_available,
            reason=None if ai.image_available else "not_configured",
            quota=_quota(image),
        ),
        max_avatars=ai.settings.ai_max_avatars,
        photo_consent_version=prompt.CONSENT_VERSION,
    )


def _run(background: BackgroundTasks, database: Database, user: AuthUser, ai: AIContext, job):
    background.add_task(service.run, database, user, ai, job)


@avatars.post("/preview", response_model=AvatarPreviewOut)
def preview(body: SpecIn, user: CurrentUser, database: Db, ai: Ai):
    """The exact prompt, model and photo use. Calls no provider."""
    return service.preview(database, user, ai, body)


@avatars.post("", response_model=AvatarOut, status_code=status.HTTP_202_ACCEPTED)
def start(
    request: Request,
    background: BackgroundTasks,
    user: CurrentUser,
    database: Db,
    ai: Ai,
    mode: Annotated[str, Form()],
    archetype: Annotated[str, Form()],
    palette: Annotated[str, Form()],
    motif: Annotated[str, Form()],
    mood: Annotated[str, Form()],
    prompt_hash: Annotated[str, Form(pattern=r"^[0-9a-f]{64}$")],
    gender_presentation: Annotated[str, Form()] = "no_preference",
    apparent_age: Annotated[str, Form()] = "no_preference",
    appearance_note: Annotated[str | None, Form()] = None,
    photo_consent: Annotated[bool, Form()] = False,
    consent_version: Annotated[str | None, Form()] = None,
    photo_file: Annotated[UploadFile | None, File()] = None,
):
    """Start one generation. The only call that sends anything to the image provider."""
    length = request.headers.get("content-length")
    if length is not None and length.isdigit() and int(length) > MAX_UPLOAD:
        raise ApiError("photo_too_large", "The photo is larger than 4 MB.", 413)
    data = photo_file.file.read(photo.MAX_BYTES + 1) if photo_file is not None else None
    spec = {
        "mode": mode, "archetype": archetype, "palette": palette, "motif": motif, "mood": mood,
        "gender_presentation": gender_presentation, "apparent_age": apparent_age,
        "appearance_note": appearance_note,
    }  # fmt: skip
    avatar, job = service.start(
        database, user, ai, spec, prompt_hash, data or None, photo_consent, consent_version
    )
    _run(background, database, user, ai, job)
    return avatar


@avatars.get("", response_model=AvatarList)
def list_avatars(user: CurrentUser, database: Db, ai: Ai):
    return service.list_avatars(database, user, ai)


@avatars.get("/{avatar_id}", response_model=AvatarOut)
def get_avatar(avatar_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.get_avatar(database, user, avatar_id)


@avatars.get("/{avatar_id}/image")
def image(avatar_id: uuid.UUID, user: CurrentUser, database: Db, ai: Ai):
    """The picture, to its owner only. Never cached, never public."""
    data, mime = service.read_image(database, user, ai, avatar_id)
    return Response(
        data, media_type=mime,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )  # fmt: skip


@avatars.post("/{avatar_id}/select", response_model=AvatarOut)
def select(avatar_id: uuid.UUID, user: CurrentUser, database: Db):
    return service.select(database, user, avatar_id)


@avatars.post("/{avatar_id}/regenerate", response_model=AvatarOut,
              status_code=status.HTTP_202_ACCEPTED)  # fmt: skip
def regenerate(
    avatar_id: uuid.UUID,
    body: RegenerateIn,
    background: BackgroundTasks,
    user: CurrentUser,
    database: Db,
    ai: Ai,
):
    """Another picture with the same choices. Needs the confirmed prompt hash again."""
    spec = service.regenerate_spec(database, user, avatar_id)
    avatar, job = service.start(database, user, ai, spec, body.prompt_hash, None, False, None)
    _run(background, database, user, ai, job)
    return avatar


@avatars.delete("/{avatar_id}", response_model=DeleteOut)
def delete(avatar_id: uuid.UUID, user: CurrentUser, database: Db, ai: Ai):
    return service.delete(database, user, ai, avatar_id)
