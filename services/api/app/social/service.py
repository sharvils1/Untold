"""Social use cases (spec 10). Every action is one database function that checks the actor, the
target, blocks, publication, caps and rate limits. This module only calls them, maps their error
codes to typed HTTP errors, and shapes the answer with allowlisted models. Logs carry nothing about
who did what to whom."""

import logging
import uuid
from typing import Any

import psycopg

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.identity.sensitive import sensitive_category
from app.privacy.public_profile import clean_card
from app.profiles.interests import INTERESTS
from app.social import schemas

log = logging.getLogger("app.social")

_INTEREST = dict(INTERESTS)
_CATEGORY = {
    "interest": "interest",
    "value": "value",
    "strength": "strength",
    "communication_style": "communication style",
    "creative_expression": "creative expression",
    "goal": "goal",
    "personality_trait": "personality trait",
    "archetype": "archetype",
    "custom": "in their words",
}

_ERRORS: dict[str, tuple[int, str]] = {
    "not_found": (404, "Not found."),
    "invalid_target": (422, "That is not someone you can do this with."),
    "profile_required": (422, "Publish your public page first, so people can see who you are."),
    "rate_limited": (429, "That is a lot at once. Try again later."),
    "cooldown": (409, "That was declined recently. Try again later."),
    "not_pending": (409, "That request is no longer waiting."),
    "circle_limit": (409, "You already own as many Circles as are allowed."),
    "circle_full": (409, "That Circle is full."),
    "owner_cannot_leave": (409, "The owner cannot leave. Delete the Circle instead."),
    "use_leave": (409, "Use leave to remove yourself."),
    "forbidden": (403, "You may not do that to this member."),
    "moderator_limit": (409, "A Circle can have at most 5 moderators."),
    "invalid_circle": (422, "That Circle is not valid."),
    "invalid_request": (422, "Invalid request."),
}


def _map(e: psycopg.errors.RaiseException) -> ApiError:
    code = e.diag.message_primary or ""
    detail = e.diag.message_detail
    if code not in _ERRORS:
        log.error("unexpected social error code")
        return ApiError("internal_error", "Internal server error", 500)
    status, message = _ERRORS[code]
    headers = None
    if code in ("rate_limited", "cooldown") and detail and detail.isdigit():
        headers = {"Retry-After": detail}
    if code == "invalid_circle" and detail:
        message = detail
    return ApiError(code, message, status, headers=headers)


def _call(database: Database, user: AuthUser, sql: str, *params: Any) -> Any:
    try:
        with database.session(user) as conn:
            return conn.execute(sql, list(params)).fetchone()[0]
    except psycopg.errors.RaiseException as e:
        raise _map(e) from None


def _person(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    if not raw:
        return None
    return {
        "handle": raw["handle"],
        "display_name": raw.get("display_name"),
        "has_avatar": raw.get("has_avatar") is True,
    }


# ---- discovery -------------------------------------------------------------------------------
def _reasons(attrs: list[dict], interests: list[dict]) -> list[str]:
    out = [f"You both: {a['label']} ({_CATEGORY.get(a['category'], a['category'])})" for a in attrs]
    out += [f"You both chose the interest {i['label']}" for i in interests]
    return out or ["Recently published"]


def discover(database: Database, user: AuthUser, limit: int, offset: int) -> list[dict[str, Any]]:
    rows = _call(database, user, "select public.social_discover(%s, %s)", limit, offset)
    out = []
    for r in rows:
        attrs = [{"category": a["category"], "label": a["label"]} for a in r["shared_attributes"]]
        interests = [
            {"id": i, "label": _INTEREST[i]} for i in r["shared_interests"] if i in _INTEREST
        ]
        cards = [c for c in (clean_card(c) for c in r["cards"]) if c is not None]
        out.append(
            {
                **(_person(r) or {}),
                "introduction": r.get("introduction"),
                "cards": cards,
                "shared_attributes": attrs,
                "shared_interests": interests,
                "reasons": _reasons(attrs, interests),
                "shared_count": len(attrs) + len(interests),
                "following": r["following"],
                "connection": r["connection"],
            }
        )
    return out


# ---- people ----------------------------------------------------------------------------------
def people(database: Database, user: AuthUser, kind: str) -> list[dict[str, Any]]:
    rows = _call(database, user, "select public.social_people(%s)", kind)
    return [{"id": r["id"], "since": r["since"], "person": _person(r["person"])} for r in rows]


def follow(database: Database, user: AuthUser, handle: str) -> dict[str, Any]:
    return _call(database, user, "select public.social_follow(%s)", handle)


def unfollow(database: Database, user: AuthUser, handle: str) -> dict[str, Any]:
    return _call(database, user, "select public.social_unfollow(%s)", handle)


def connect(database: Database, user: AuthUser, handle: str) -> dict[str, Any]:
    return _call(database, user, "select public.social_connect(%s)", handle)


def respond(database: Database, user: AuthUser, cid: uuid.UUID, accept: bool) -> dict[str, Any]:
    return _call(database, user, "select public.social_connection_respond(%s, %s)", cid, accept)


def end_connection(database: Database, user: AuthUser, cid: uuid.UUID) -> dict[str, Any]:
    return _call(database, user, "select public.social_connection_end(%s)", cid)


def block(database: Database, user: AuthUser, handle: str) -> dict[str, Any]:
    return _call(database, user, "select public.social_block(%s)", handle)


def unblock(database: Database, user: AuthUser, bid: uuid.UUID) -> dict[str, Any]:
    return _call(database, user, "select public.social_unblock(%s)", bid)


def notifications(database: Database, user: AuthUser) -> dict[str, Any]:
    raw = _call(database, user, "select public.social_notifications(%s)", 50)
    items = []
    for n in raw["items"]:
        actor = _person(n["actor"])
        if actor is None:
            continue
        items.append(
            {
                "id": n["id"],
                "kind": n["kind"],
                "created_at": n["created_at"],
                "read": n["read"],
                "actor": actor,
                "circle": n.get("circle"),
            }
        )
    return {"unread": raw["unread"], "items": items}


def mark_read(database: Database, user: AuthUser, ids: list[uuid.UUID] | None) -> dict[str, Any]:
    return _call(database, user, "select public.social_notifications_read(%s)", ids)


# ---- circles ---------------------------------------------------------------------------------
def _check_circle_text(name: str, description: str | None) -> None:
    if sensitive_category(name, description or ""):
        raise ApiError(
            "sensitive_category",
            "UNTOLD does not support Circles about health, sexuality, religion, politics, "
            "ethnicity, immigration status or precise location: membership would reveal them.",
            422,
        )


def circle_create(database: Database, user: AuthUser, body: schemas.CircleIn) -> dict[str, Any]:
    _check_circle_text(body.name, body.description)
    return _call(
        database,
        user,
        "select public.social_circle_create(%s, %s, %s)",
        body.name,
        body.description,
        body.visibility,
    )


def circle_update(
    database: Database, user: AuthUser, cid: uuid.UUID, body: schemas.CircleIn
) -> dict[str, Any]:
    _check_circle_text(body.name, body.description)
    return _call(
        database,
        user,
        "select public.social_circle_update(%s, %s, %s, %s)",
        cid,
        body.name,
        body.description,
        body.visibility,
    )


def circle_delete(database: Database, user: AuthUser, cid: uuid.UUID) -> dict[str, Any]:
    return _call(database, user, "select public.social_circle_delete(%s)", cid)


def circle_get(database: Database, user: AuthUser, cid: uuid.UUID) -> dict[str, Any]:
    raw = _call(database, user, "select public.social_circle_get(%s)", cid)
    if raw["members"] is not None:
        raw["members"] = [{**m, "person": _person(m["person"])} for m in raw["members"]]
    if raw["requests"] is not None:
        raw["requests"] = [{**r, "person": _person(r["person"])} for r in raw["requests"]]
    return raw


def circles_discover(
    database: Database, user: AuthUser, limit: int, offset: int
) -> list[dict[str, Any]]:
    return _call(database, user, "select public.social_circles_discover(%s, %s)", limit, offset)


def circles_mine(database: Database, user: AuthUser) -> dict[str, Any]:
    return _call(database, user, "select public.social_circles_mine()")


def circle_join(database: Database, user: AuthUser, cid: uuid.UUID) -> dict[str, Any]:
    return _call(database, user, "select public.social_circle_join(%s)", cid)


def circle_leave(database: Database, user: AuthUser, cid: uuid.UUID) -> dict[str, Any]:
    return _call(database, user, "select public.social_circle_leave(%s)", cid)


def circle_request(
    database: Database, user: AuthUser, rid: uuid.UUID, approve: bool
) -> dict[str, Any]:
    return _call(
        database, user, "select public.social_circle_request_respond(%s, %s)", rid, approve
    )


def circle_member_remove(
    database: Database, user: AuthUser, mid: uuid.UUID, ban: bool
) -> dict[str, Any]:
    return _call(database, user, "select public.social_circle_member_remove(%s, %s)", mid, ban)


def circle_member_role(
    database: Database, user: AuthUser, mid: uuid.UUID, role: str
) -> dict[str, Any]:
    return _call(database, user, "select public.social_circle_member_role(%s, %s)", mid, role)
