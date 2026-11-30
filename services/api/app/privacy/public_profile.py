"""Allowlist serializer for a whole public profile (spec 09, privacy rule 2).

The input is what `public.public_profile_view` returned. This module copies named fields out of it
and ignores everything else, so a field added to the database output later is not exposed by
accident. It repeats the attribute rule of spec 05 (`identity.serializer.public_view`) on the way
out, and fails closed on a card whose content does not look exactly like a card.

Pure: no database, no clock, no randomness.
"""

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from app.cards import engine
from app.identity.rules import PUBLIC_ELIGIBLE_SUPPORT
from app.identity.sensitive import sensitive_category
from app.identity.serializer import public_view
from app.profiles.interests import INTERESTS

MAX_CARDS = 6
CLAIM_KINDS = ("stated", "observed", "inferred")
_SEED = re.compile(r"^[0-9a-f]{8}$")
_LABELS = dict(INTERESTS)


def _text(value: Any, limit: int) -> str | None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return None
    return value


def _card(raw: Any) -> dict[str, Any] | None:
    """One public card, or None if anything about it is not as expected."""
    if not isinstance(raw, Mapping):
        return None
    title, description, lens = (
        _text(raw.get("title"), 60),
        _text(raw.get("description"), 240),
        _text(raw.get("lens"), 60),
    )
    art = raw.get("art")
    claims_in = raw.get("claims")
    if not (title and description and lens and isinstance(art, Mapping)):
        return None
    if not isinstance(claims_in, list) or not 1 <= len(claims_in) <= 8:
        return None
    if not (
        art.get("palette") in engine.PALETTES
        and art.get("motif") in engine.MOTIFS
        and art.get("composition") in engine.COMPOSITIONS
        and isinstance(art.get("seed"), str)
        and _SEED.fullmatch(art["seed"])
    ):
        return None
    claims = []
    for c in claims_in:
        if not isinstance(c, Mapping) or c.get("kind") not in CLAIM_KINDS:
            return None
        category, label, value = (
            _text(c.get("category"), 40),
            _text(c.get("label"), 80),
            _text(c.get("value"), 400),
        )
        if not (category and label and value):
            return None
        claims.append({"category": category, "label": label, "value": value, "kind": c["kind"]})
    return {
        "id": str(raw.get("id")),
        "lens": lens,
        "title": title,
        "description": description,
        "claims": claims,
        "art": {k: art[k] for k in ("palette", "motif", "composition", "seed")},
    }


def clean_card(raw: Any) -> dict[str, Any] | None:
    """One public card from function output, or None. Same rules as the public profile."""
    return _card(raw)


def _published_at(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).isoformat()
        except ValueError:
            return None
    return None


def build_public_body(raw: Mapping[str, Any], *, with_published_at: bool = True) -> dict[str, Any]:
    """The exact JSON a visitor receives, copied field by field from `raw`."""
    intro = _text(raw.get("introduction"), 280)
    if intro is not None and sensitive_category(intro, ""):
        intro = None
    interest_ids = raw.get("interests")
    interests = [
        {"id": i, "label": _LABELS[i]}
        for i in (interest_ids if isinstance(interest_ids, list) else [])
        if isinstance(i, str) and i in _LABELS
    ]
    attribute_rows = [
        a
        for a in (raw.get("attributes") if isinstance(raw.get("attributes"), list) else [])
        if isinstance(a, Mapping)
        and all(k in a for k in ("id", "category", "label", "value", "status", "visibility"))
        and a.get("support") in PUBLIC_ELIGIBLE_SUPPORT
    ]
    cards = []
    for c in raw.get("cards") if isinstance(raw.get("cards"), list) else []:
        card = _card(c)
        if card is not None and len(cards) < MAX_CARDS:
            cards.append(card)
    body: dict[str, Any] = {
        "handle": raw["handle"] if isinstance(raw.get("handle"), str) else None,
        "display_name": _text(raw.get("display_name"), 40),
        "introduction": intro,
        "interests": interests,
        "attributes": public_view(attribute_rows),
        "cards": cards,
        "has_avatar": raw.get("has_avatar") is True,
    }
    if with_published_at:
        body["published_at"] = _published_at(raw.get("published_at"))
    return body


def is_empty(body: Mapping[str, Any]) -> bool:
    """True if there is nothing worth publishing: no name, words, interests, attributes, cards or
    avatar."""
    return not (
        body["display_name"]
        or body["introduction"]
        or body["interests"]
        or body["attributes"]
        or body["cards"]
        or body["has_avatar"]
    )


def _digest(value: Any) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def content_hash(body: Mapping[str, Any]) -> str:
    """Hash of what a visitor would see, without the publication time. This is the token the user
    confirms in the preview."""
    return _digest({k: v for k, v in body.items() if k != "published_at"})


def etag(body: Mapping[str, Any]) -> str:
    """A strong validator over the whole public body."""
    return f'"{_digest(body)[:32]}"'
