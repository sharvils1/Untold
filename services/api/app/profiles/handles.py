"""Public handles (spec 09). Pure: no database, no clock.

The reserved set mirrors public.reserved_handles in migration 0012; a test proves they are equal.
The database enforces the same rules, so a bug here is not the last line of defence.
"""

import re

from app.errors import ApiError

HANDLE_PATTERN = re.compile(r"^[a-z0-9_]{3,24}$")

RESERVED_HANDLES = frozenset(
    (
        "about",
        "account",
        "accounts",
        "admin",
        "administrator",
        "anon",
        "anonymous",
        "api",
        "app",
        "assets",
        "auth",
        "avatar",
        "avatars",
        "billing",
        "blog",
        "brand",
        "card",
        "cards",
        "cdn",
        "connections",
        "contact",
        "create",
        "dashboard",
        "delete",
        "demo",
        "design",
        "discover",
        "docs",
        "edit",
        "email",
        "everyone",
        "example",
        "explore",
        "faq",
        "feed",
        "follow",
        "followers",
        "following",
        "ftp",
        "halloween",
        "haunted",
        "haunted_mirror",
        "help",
        "home",
        "identity",
        "images",
        "index",
        "inbox",
        "legal",
        "login",
        "logout",
        "mail",
        "me",
        "messages",
        "mirror",
        "mod",
        "moderator",
        "new",
        "nobody",
        "notifications",
        "null",
        "official",
        "onboarding",
        "pay",
        "payments",
        "press",
        "privacy",
        "private",
        "profile",
        "profiles",
        "public",
        "reconcile",
        "register",
        "review",
        "root",
        "search",
        "security",
        "settings",
        "signin",
        "sign_in",
        "signout",
        "sign_out",
        "signup",
        "sign_up",
        "staff",
        "static",
        "status",
        "studio",
        "summon",
        "support",
        "system",
        "team",
        "terms",
        "test",
        "tos",
        "u",
        "undefined",
        "untold",
        "user",
        "users",
        "www",
        "you",
    )
)


def validate_handle(raw: str) -> str:
    """The handle exactly as given, if it is allowed. Capitals are rejected, not changed."""
    if not isinstance(raw, str) or not HANDLE_PATTERN.fullmatch(raw):
        raise ApiError(
            "invalid_handle",
            "A handle is 3 to 24 characters: lowercase letters, digits and underscores.",
            422,
        )
    if raw in RESERVED_HANDLES:
        raise ApiError("reserved_handle", "That handle is reserved. Choose another.", 422)
    return raw


def lookup_handle(raw: str) -> str | None:
    """A handle taken from a URL, lowercased, or None when it cannot be a handle at all."""
    candidate = raw.lower() if isinstance(raw, str) else ""
    return candidate if HANDLE_PATTERN.fullmatch(candidate) else None
