"""Allowlist serializer for what other people may see (spec 05 requirement 21, privacy rule 2).

Output is built by copying named fields from rows that qualify. It never serializes a whole
attribute and strips fields afterwards, so a field added to the table later is not exposed.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from app.identity.rules import PUBLIC_ELIGIBLE_SUPPORT

PUBLIC_FIELDS = ("id", "category", "label", "value")


def public_view(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """rows need status, visibility, support and the allowlisted fields."""
    out = []
    for r in rows:
        if r["status"] == "removed" or r["visibility"] != "public":
            continue
        if r["support"] not in PUBLIC_ELIGIBLE_SUPPORT:
            continue
        out.append({"id": str(r["id"]), "category": r["category"], "label": r["label"],
                    "value": r["value"]})  # fmt: skip
    out.sort(key=lambda e: (e["category"], e["label"], e["id"]))
    return out
