"""Deterministic snapshot content (spec 05). Pure.

A snapshot holds only the user's own active statements. No evidence, provider, source id,
decision id, timestamp or user id enters it, so the same statements always give the same bytes
and the same SHA-256, whatever order they were stored in.
"""

import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any

FORMAT = 1
# The only keys an attribute entry may have. A test asserts nothing else can slip in.
ENTRY_KEYS = (
    "id", "key", "category", "label", "value", "basis", "confidence", "visibility", "origin",
    "edited",
)  # fmt: skip


def _entry(a: Mapping[str, Any]) -> dict[str, Any]:
    confidence = a["confidence"]
    return {
        "id": str(a["id"]),
        "key": a["attr_key"],
        "category": a["category"],
        "label": a["label"],
        "value": a["value"],
        "basis": a["basis"],
        "confidence": None if confidence is None else f"{float(confidence):.3f}",
        "visibility": a["visibility"],
        "origin": a["origin"],
        "edited": a["status"] == "edited",
    }


def build_content(attributes: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    active = [a for a in attributes if a["status"] != "removed"]
    entries = [_entry(a) for a in active]
    entries.sort(key=lambda e: (e["category"], e["key"], e["id"]))
    return {"format": FORMAT, "attributes": entries}


def canonical_json(content: Mapping[str, Any]) -> str:
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_hash(content: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(content).encode("utf-8")).hexdigest()
