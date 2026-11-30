"""Pure rules of the canonical identity (spec 05). No database, no clock, no randomness.

Everything here is a function of its arguments, so it can be property-tested without a database.
"""

import hashlib
import re
import uuid
from dataclasses import dataclass

SUPPORT_STATES = ("authored", "supported", "source_rejected", "source_deleted")
PUBLIC_ELIGIBLE_SUPPORT = ("authored", "supported")
PROMOTABLE_ACTIONS = ("accept", "edit", "keep_multiple")


@dataclass(frozen=True)
class Claim:
    """One member of a reconciliation group, as it stands now."""

    discovery_id: uuid.UUID
    label: str
    value: str
    basis: str
    confidence: float


@dataclass(frozen=True)
class GroupInfo:
    group_key: str
    kind: str
    category: str
    basis: str
    confidence: float | None
    members: tuple[Claim, ...]


@dataclass(frozen=True)
class Draft:
    """An attribute about to enter the identity. Always confirmed and private."""

    attr_key: str
    category: str
    label: str
    value: str
    basis: str
    confidence: float
    sources: tuple[tuple[uuid.UUID, str], ...]  # (discovery id, role)


def value_key(value: str) -> str:
    """Eight hex characters identifying a statement within its group, stable across runs."""
    norm = re.sub(r"\s+", " ", value.strip().casefold())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:8]


def _claim_draft(group: GroupInfo, claim: Claim, key: str, supporting: list[Claim]) -> Draft:
    sources = [(claim.discovery_id, "chosen")]
    sources += [(c.discovery_id, "supporting") for c in supporting]
    agreement = group.kind == "agreement" and group.confidence is not None
    return Draft(
        attr_key=key,
        category=group.category,
        label=claim.label,
        value=claim.value,
        basis=group.basis if agreement else claim.basis,
        confidence=float(group.confidence) if agreement else claim.confidence,  # type: ignore[arg-type]
        sources=tuple(sources),
    )


def drafts_from_decision(
    group: GroupInfo,
    action: str,
    chosen: list[uuid.UUID],
    edited_label: str | None,
    edited_value: str | None,
) -> list[Draft]:
    """The attributes a decision produces. The caller has already checked eligibility.

    accept: one attribute with the chosen wording (agreement groups add the other members as
    supporting sources). keep_multiple: one per chosen claim. edit: the user's own wording, with
    every member as a supporting source. Never merges or invents text.
    """
    by_id = {m.discovery_id: m for m in group.members}
    if action == "accept":
        (only,) = chosen
        claim = by_id[only]
        others = [m for m in group.members if m is not claim] if group.kind == "agreement" else []
        return [_claim_draft(group, claim, group.group_key, others)]
    if action == "keep_multiple":
        drafts = [
            _claim_draft(group, by_id[i], f"{group.group_key}~{value_key(by_id[i].value)}", [])
            for i in chosen
        ]
        keys = [d.attr_key for d in drafts]
        if len(set(keys)) != len(keys):  # two chosen claims with the same wording are one claim
            seen: set[str] = set()
            drafts = [d for d in drafts if not (d.attr_key in seen or seen.add(d.attr_key))]
        return drafts
    if action == "edit":
        assert edited_label is not None and edited_value is not None
        confidences = [m.confidence for m in group.members]
        confidence = float(group.confidence) if group.confidence is not None else min(confidences)
        return [
            Draft(
                attr_key=group.group_key,
                category=group.category,
                label=edited_label,
                value=edited_value,
                basis=group.basis,
                confidence=confidence,
                sources=tuple((m.discovery_id, "supporting") for m in group.members),
            )
        ]
    raise ValueError(f"action {action!r} is not promotable")


def derive_status(label: str, value: str, original_label: str, original_value: str) -> str:
    """confirmed while the text is the text it entered with, edited otherwise."""
    return "confirmed" if (label, value) == (original_label, original_value) else "edited"


def support_state(origin: str, links: list[str | None]) -> str:
    """links: for each source link, the linked discovery's status, or None when it was deleted."""
    if origin == "authored":
        return "authored"
    if any(s is not None and s != "rejected" for s in links):
        return "supported"
    if any(s is not None for s in links):
        return "source_rejected"
    return "source_deleted"
