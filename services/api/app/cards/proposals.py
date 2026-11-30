"""Model-written card proposals: payload, instruction, schema and validation (spec 07). Pure.

Nothing the model returns is trusted. The server builds the claims, the model only chooses words
and an art direction, and every word must be grounded in the claims it cites (grounding.py).
"""

import hashlib
from collections.abc import Mapping, Sequence
from typing import Any

from app.cards import engine, grounding
from app.cards.engine import ProposalError
from app.errors import ApiError
from app.identity.sensitive import sensitive_category
from app.identity.snapshot import canonical_json
from app.review.service import clean_text

INSTRUCTION_VERSION = "card-copy-1"
MAX_PROPOSALS = 3
MAX_STATEMENTS = 4
ART_RATIONALE = "Palette, motif and composition were chosen by the mirror for these claims."

INSTRUCTIONS = (
    "You write short wording for an identity card from the claims in the input. "
    "Use only words that appear in the claims. Do not add facts, numbers, names, places, "
    "traits, adjectives, negations or intensifiers that the claims do not contain. "
    "Prefer the claim wording; join and shorten it, do not reinterpret it. "
    "Each statement must list the aliases (c1, c2, ...) of the claims it uses. "
    "Write the title at most 60 characters. Write at most 3 short statements, 240 characters "
    "in total. Claims marked inferred were inferred by an assistant, not stated by the person: "
    "do not present them as fact. Return 1 to 3 different proposals. Choose palette, motif and "
    "composition from the allowed values."
)

_ART = {
    "palette": engine.PALETTES,
    "motif": engine.MOTIFS,
    "composition": engine.COMPOSITIONS,
}
_KEYS = {"title", "statements", "palette", "motif", "composition"}


def payload_for(attributes: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], list[dict]]:
    """The exact data sent to the provider, and the server-side claims behind each alias.

    Aliases follow rank order (variant 0). The payload has no ids, categories, evidence, source
    names or visibility: only label, value, kind and confidence.
    """
    claims = engine.order_claims(attributes, 0)
    payload = {
        "instruction_version": INSTRUCTION_VERSION,
        "claims": [
            {
                "alias": f"c{i}",
                "label": c["label"],
                "value": c["value"],
                "kind": c["kind"],
                "confidence": c["confidence"],
            }
            for i, c in enumerate(claims, 1)
        ],
    }
    return payload, claims


def payload_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        canonical_json({"instructions": INSTRUCTIONS, "payload": payload}).encode()
    ).hexdigest()


def response_schema(aliases: Sequence[str]) -> dict[str, Any]:
    """Strict JSON schema for the provider's structured output."""
    proposal = {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "statements": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                        "cites": {
                            "type": "array",
                            "items": {"type": "string", "enum": list(aliases)},
                        },
                    },
                    "required": ["text", "cites"],
                    "additionalProperties": False,
                },
            },
            **{k: {"type": "string", "enum": list(v)} for k, v in _ART.items()},
        },
        "required": sorted(_KEYS),
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"proposals": {"type": "array", "items": proposal}},
        "required": ["proposals"],
        "additionalProperties": False,
    }


def _safe_line(text: Any, limit: int, field: str) -> str:
    if not isinstance(text, str):
        raise ProposalError("invalid_shape", f"{field} must be text.")
    try:
        cleaned = clean_text(text, field, limit)
    except ApiError:
        raise ProposalError("unsafe_text", f"{field} is not acceptable text.") from None
    if sensitive_category(cleaned, ""):
        raise ProposalError("unsafe_text", f"{field} touches a sensitive category.")
    return cleaned


def validate_proposal(
    raw: Any, claims: Sequence[Mapping[str, Any]], concept_key: str
) -> dict[str, Any]:
    """Card content for one raw proposal, or ProposalError with a stable code."""
    if not isinstance(raw, dict) or set(raw) != _KEYS:
        raise ProposalError("invalid_shape", "Unexpected proposal shape.")
    statements = raw["statements"]
    if not isinstance(statements, list) or not 1 <= len(statements) <= MAX_STATEMENTS:
        raise ProposalError("invalid_shape", "A proposal has 1 to 4 statements.")
    by_alias = {f"c{i}": c for i, c in enumerate(claims, 1)}
    everything = grounding.vocabulary(claims)

    title = _safe_line(raw["title"], engine.TITLE_MAX, "Title")
    if grounding.unsupported_words(title, everything):
        raise ProposalError("unsupported_claim", "The title says something the claims do not.")

    parts = []
    for s in statements:
        if not isinstance(s, dict) or set(s) != {"text", "cites"}:
            raise ProposalError("invalid_shape", "Unexpected statement shape.")
        cites = s["cites"]
        if not isinstance(cites, list) or not cites or not all(isinstance(c, str) for c in cites):
            raise ProposalError("unknown_citation", "A statement must cite a claim.")
        if any(c not in by_alias for c in cites):
            raise ProposalError("unknown_citation", "A statement cites a claim not in the request.")
        text = _safe_line(s["text"], engine.DESCRIPTION_MAX, "Statement")
        text = grounding.INFERRED_MARK.sub("", text).strip()
        if not text:
            raise ProposalError("invalid_shape", "A statement is empty.")
        if grounding.unsupported_words(text, grounding.vocabulary(by_alias[c] for c in cites)):
            raise ProposalError(
                "unsupported_claim", "A statement says something its claims do not."
            )
        if any(by_alias[c]["kind"] == "inferred" for c in cites):
            text = engine.INFERRED_PREFIX + text
        parts.append(text)
    description = " ".join(parts)
    if len(description) > engine.DESCRIPTION_MAX:
        raise ProposalError("too_long", "The description is too long.")

    art = {k: raw[k] for k in _ART}
    if any(not isinstance(v, str) or v not in _ART[k] for k, v in art.items()):
        raise ProposalError("invalid_shape", "Unknown art value.")
    if art["composition"] not in engine.allowed_compositions(len(claims)):
        raise ProposalError("invalid_shape", "That composition does not fit this many claims.")
    art |= {
        "seed": hashlib.sha256(f"{concept_key}:ai:{title}".encode()).hexdigest()[:8],
        "source": "ai",
        "rationale": ART_RATIONALE,
    }
    content = {
        "format": engine.FORMAT,
        "lens": engine.LENS_SELECTION,
        "variant": 0,
        "title": title,
        "title_source": "ai",
        "description": description,
        "description_source": "ai",
        "claims": [dict(c) for c in claims],
        "art": art,
    }
    engine.validate_content(content)
    return content


def validate_all(
    raw: Any, claims: Sequence[Mapping[str, Any]], concept_key: str
) -> tuple[list[dict[str, Any]], list[str]]:
    """Kept contents (at most 3, no duplicates) and the reason code of each rejected proposal."""
    items = raw.get("proposals") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return [], ["invalid_shape"]
    kept: list[dict[str, Any]] = []
    rejected: list[str] = []
    seen: set[str] = set()
    for item in items:
        try:
            content = validate_proposal(item, claims, concept_key)
        except ProposalError as e:
            rejected.append(e.code)
            continue
        digest = engine.content_hash(content)
        if digest in seen:
            rejected.append("duplicate")
        elif len(kept) >= MAX_PROPOSALS:
            rejected.append("too_many")
        else:
            seen.add(digest)
            kept.append(content)
    return kept, rejected
