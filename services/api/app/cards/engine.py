"""Card concepts and content (spec 06). Pure: no I/O, no clock, no randomness.

The engine groups a user's active canonical attributes into concepts (lenses), then composes card
content from the claims. It adds no statement about the person: titles are claim labels, the
description is the claim values, and art direction is a choice from closed vocabularies. The same
attributes always give the same bytes, whatever order they arrive in.
"""

import hashlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.cards import grounding
from app.identity.snapshot import canonical_json

FORMAT = 1
MIN_ATTRIBUTES = 2
MAX_CLAIMS = 8
MAX_PER_GENERATION = 6
MAX_CARDS = 24
TITLE_MAX = 60
DESCRIPTION_MAX = 240
INFERRED_PREFIX = "Inferred: "
ELLIPSIS = "…"
TITLE_SEPARATORS = (" & ", " · ", " + ")

# Closed vocabularies. The renderer holds the same lists in packages/card-renderer; a contract
# test keeps them equal.
PALETTES = ("ember", "moonlit", "verdigris", "violet", "bone", "tide", "rust", "ink")
MOTIFS = ("moon", "keyhole", "candle", "mirror", "thread", "lantern", "door", "compass")
COMPOSITIONS = ("centered", "framed", "ledger")
CLAIM_KINDS = ("stated", "observed", "inferred")
SOURCES = ("engine", "user", "ai")
LENS_SELECTION = "selection"  # the lens of a card made from claims the user chose (spec 07)

CATEGORY_ART = {
    "interest": ("verdigris", "lantern"),
    "value": ("bone", "mirror"),
    "strength": ("ember", "candle"),
    "communication_style": ("tide", "thread"),
    "creative_expression": ("violet", "moon"),
    "goal": ("rust", "compass"),
    "personality_trait": ("moonlit", "keyhole"),
    "archetype": ("ink", "door"),
    "custom": ("ink", "keyhole"),
}
ART_RATIONALE = (
    "Palette and motif follow the category of the leading claim. Composition follows the number "
    "of claims."
)
_BASIS_RANK = {"user_stated": 0, "explicit": 1, "mixed": 2, "inferred": 3}
# Keys a claim may have. A test asserts nothing else can enter a card (no evidence, no provider).
CLAIM_KEYS = ("attribute_id", "category", "label", "value", "kind", "basis", "confidence")
ART_KEYS = ("palette", "motif", "composition", "seed", "source", "rationale")
CONTENT_KEYS = (
    "format", "lens", "variant", "title", "title_source", "description", "description_source",
    "claims", "art",
)  # fmt: skip


@dataclass(frozen=True)
class Concept:
    concept_key: str
    lens: str
    attributes: tuple[Mapping[str, Any], ...]


class ProposalError(ValueError):
    """The content is not a valid card. `code` is a stable machine-readable reason."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


# ---- helpers -------------------------------------------------------------------------------


def concept_key(attribute_ids: Iterable[Any]) -> str:
    joined = "\n".join(sorted(str(i) for i in attribute_ids))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def content_hash(content: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(content).encode("utf-8")).hexdigest()


def claim_kind(attribute: Mapping[str, Any]) -> str:
    if attribute["basis"] == "user_stated":
        return "stated"
    return "inferred" if attribute["basis"] == "inferred" else "observed"


def _rank(a: Mapping[str, Any]) -> tuple:
    confidence = a.get("confidence")
    return (
        _BASIS_RANK[a["basis"]],
        -(0.0 if confidence is None else float(confidence)),
        a["label"].lower(),
        str(a["id"]),
    )


def _cut(text: str, limit: int, at_word: bool) -> str:
    if len(text) <= limit:
        return text
    head = text[: limit - 1]
    if at_word:
        space = head.rfind(" ")
        if space >= limit // 2:
            head = head[:space]
    return head.rstrip() + ELLIPSIS


def claim_entry(a: Mapping[str, Any]) -> dict[str, Any]:
    confidence = a.get("confidence")
    return {
        "attribute_id": str(a["id"]),
        "category": a["category"],
        "label": a["label"],
        "value": a["value"],
        "kind": claim_kind(a),
        "basis": a["basis"],
        "confidence": None if confidence is None else f"{float(confidence):.3f}",
    }


def order_claims(attributes: Iterable[Mapping[str, Any]], variant: int) -> list[dict[str, Any]]:
    """Rank order, rotated left by the variant so a variant changes which claim leads."""
    ordered = sorted(attributes, key=_rank)[:MAX_CLAIMS]
    if ordered:
        shift = variant % len(ordered)
        ordered = ordered[shift:] + ordered[:shift]
    return [claim_entry(a) for a in ordered]


# ---- concepts ------------------------------------------------------------------------------


def concepts(attributes: Iterable[Mapping[str, Any]]) -> list[Concept]:
    """Distinct concepts over the active attributes, best first. Empty below MIN_ATTRIBUTES."""
    active = sorted((a for a in attributes if a["status"] != "removed"), key=_rank)
    if len(active) < MIN_ATTRIBUTES:
        return []
    by_category: dict[str, list[Mapping[str, Any]]] = {}
    for a in active:
        by_category.setdefault(a["category"], []).append(a)
    candidates: list[tuple[str, list[Mapping[str, Any]]]] = []
    if len(by_category) >= 2:
        best = sorted((rows[0] for rows in by_category.values()), key=_rank)[:5]
        candidates.append(("signature", best))
    for category in sorted(by_category, key=lambda c: (-len(by_category[c]), c)):
        if len(by_category[category]) >= 2:
            candidates.append((f"category:{category}", by_category[category][:6]))
    authored = [a for a in active if a["basis"] == "user_stated"]
    if len(authored) >= 2:
        candidates.append(("stated", authored[:MAX_CLAIMS]))
    inferred = [a for a in active if a["basis"] == "inferred"]
    if len(inferred) >= 2:
        candidates.append(("inferred", inferred[:MAX_CLAIMS]))
    for a in active[:2]:
        candidates.append(("spotlight", [a]))
    seen: set[str] = set()
    out = []
    for lens, rows in candidates:
        key = concept_key(a["id"] for a in rows)
        if key in seen:
            continue
        seen.add(key)
        out.append(Concept(key, lens, tuple(rows)))
    return out


# ---- composition ---------------------------------------------------------------------------


def _title(claims: Sequence[Mapping[str, Any]], separator: str) -> str:
    labels = [c["label"] for c in claims]
    if len(labels) == 1:
        text = labels[0]
    elif len(labels) == 2:
        text = labels[0] + separator + labels[1]
    else:
        text = f"{labels[0]}{separator}{labels[1]}{separator}{len(labels) - 2} more"
    return _cut(text, TITLE_MAX, at_word=False)


def _description(claims: Sequence[Mapping[str, Any]]) -> str:
    observed = [c["value"] for c in claims if c["kind"] != "inferred"]
    if observed:
        return _cut(" ".join(observed), DESCRIPTION_MAX, at_word=True)
    joined = " ".join(c["value"] for c in claims)
    return INFERRED_PREFIX + _cut(joined, DESCRIPTION_MAX - len(INFERRED_PREFIX), at_word=True)


def allowed_compositions(n: int) -> list[str]:
    return [
        c
        for c, ok in (
            ("centered", n <= 3),
            ("framed", 2 <= n <= 5),
            ("ledger", n >= 3),
        )
        if ok
    ]


def _art(claims: Sequence[Mapping[str, Any]], key: str, variant: int) -> dict[str, str]:
    palette, motif = CATEGORY_ART[claims[0]["category"]]
    allowed = allowed_compositions(len(claims))
    return {
        "palette": PALETTES[(PALETTES.index(palette) + variant) % len(PALETTES)],
        "motif": MOTIFS[(MOTIFS.index(motif) + variant) % len(MOTIFS)],
        "composition": allowed[variant % len(allowed)],
        "seed": hashlib.sha256(f"{key}:{variant}".encode()).hexdigest()[:8],
        "source": "engine",
        "rationale": ART_RATIONALE,
    }


def compose(
    claims: Sequence[Mapping[str, Any]],
    lens: str,
    variant: int,
    key: str,
    keep: Mapping[str, Any] | None = None,
    keep_ai: bool = False,
) -> dict[str, Any]:
    """Card content from claims in the given order. Fields the user wrote (`keep`, a previous
    content) are carried over; everything else is derived from the claims. Fields the model wrote
    are carried over only with `keep_ai` (an edit that leaves the claims as they are): model text
    is not reproducible and is never re-made from different claims."""
    claims = [dict(c) for c in claims]
    separator = TITLE_SEPARATORS[variant % len(TITLE_SEPARATORS)]
    content: dict[str, Any] = {
        "format": FORMAT,
        "lens": lens,
        "variant": variant,
        "title": _title(claims, separator),
        "title_source": "engine",
        "description": _description(claims),
        "description_source": "engine",
        "claims": claims,
        "art": _art(claims, key, variant),
    }
    if keep is not None:
        kept = ("user", "ai") if keep_ai else ("user",)
        for field in ("title", "description"):
            if keep.get(f"{field}_source") in kept:
                content[field] = keep[field]
                content[f"{field}_source"] = keep[f"{field}_source"]
        if keep["art"].get("source") in kept:
            content["art"] = dict(keep["art"])
    return content


def propose(concept: Concept, variant: int = 0) -> dict[str, Any]:
    return compose(order_claims(concept.attributes, variant), concept.lens, variant,
                   concept.concept_key)  # fmt: skip


# ---- validation ----------------------------------------------------------------------------


def _one_line(text: Any, field: str, limit: int) -> None:
    if not isinstance(text, str) or not text.strip():
        raise ProposalError("invalid_card", f"{field} is required.")
    if len(text) > limit:
        raise ProposalError("invalid_card", f"{field} is longer than {limit} characters.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise ProposalError("invalid_card", f"{field} must be one line.")


def check_grounded(content: Mapping[str, Any]) -> None:
    """Engine-sourced title and description must come only from the claims (requirement 3)."""
    claims = content["claims"]
    if content["title_source"] == "engine":
        if content["title"] not in {_title(claims, sep) for sep in TITLE_SEPARATORS}:
            raise ProposalError("ungrounded", "The title is not built from the claim labels.")
    if content["description_source"] == "engine":
        text = content["description"]
        if all(c["kind"] == "inferred" for c in claims):
            if not text.startswith(INFERRED_PREFIX):
                raise ProposalError("ungrounded", "Inferred text must be marked as inferred.")
            text = text[len(INFERRED_PREFIX) :]
            pool = [c["value"] for c in claims]
        else:
            pool = [c["value"] for c in claims if c["kind"] != "inferred"]
        body = text.removesuffix(ELLIPSIS)
        if not " ".join(pool).startswith(body):
            raise ProposalError("ungrounded", "The description is not built from the claim values.")


def check_ai_grounded(content: Mapping[str, Any]) -> None:
    """Model-written text may use only function words and words of the card's own claims, and an
    all-inferred description is marked (spec 07 requirement 10). Runs on every write."""
    claims = content["claims"]
    allowed = grounding.vocabulary(claims)
    for field in ("title", "description"):
        if content[f"{field}_source"] == "ai" and grounding.unsupported_words(
            content[field], allowed
        ):
            raise ProposalError("ungrounded", f"The {field} says something the claims do not.")
    if (
        content["description_source"] == "ai"
        and all(c["kind"] == "inferred" for c in claims)
        and not content["description"].startswith(INFERRED_PREFIX.strip())
    ):
        raise ProposalError("ungrounded", "Inferred text must be marked as inferred.")


def validate_content(content: Mapping[str, Any]) -> None:
    """Structure, vocabularies, lengths and grounding. Raises ProposalError."""
    if set(content) != set(CONTENT_KEYS) or content["format"] != FORMAT:
        raise ProposalError("invalid_card", "Unexpected card shape.")
    _one_line(content["title"], "Title", TITLE_MAX)
    _one_line(content["description"], "Description", DESCRIPTION_MAX)
    for field in ("title_source", "description_source"):
        if content[field] not in SOURCES:
            raise ProposalError("invalid_card", f"Unknown {field}.")
    claims = content["claims"]
    if not 1 <= len(claims) <= MAX_CLAIMS:
        raise ProposalError("invalid_card", "A card has 1 to 8 claims.")
    seen = set()
    for c in claims:
        if set(c) != set(CLAIM_KEYS) or c["kind"] not in CLAIM_KINDS:
            raise ProposalError("invalid_card", "Unexpected claim shape.")
        if c["attribute_id"] in seen:
            raise ProposalError("invalid_card", "A claim appears twice.")
        seen.add(c["attribute_id"])
    art = content["art"]
    if set(art) != set(ART_KEYS):
        raise ProposalError("invalid_card", "Unexpected art direction shape.")
    for field, vocabulary in (("palette", PALETTES), ("motif", MOTIFS),
                              ("composition", COMPOSITIONS), ("source", SOURCES)):  # fmt: skip
        if art[field] not in vocabulary:
            raise ProposalError("invalid_card", f"Unknown {field}.")
    if not isinstance(content["variant"], int) or content["variant"] < 0:
        raise ProposalError("invalid_card", "Invalid variant.")
    check_grounded(content)
    check_ai_grounded(content)
