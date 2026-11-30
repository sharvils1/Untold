"""Helpers for extraction import tests. Documents here are TEST-AUTHORED, not real assistant output."""

import copy
import json
import uuid
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "extraction"
PLACEHOLDER = "{{EXTRACTION_ID}}"


def evidence(provider: str, kind: str = "observation", text: str = "Synthetic evidence for tests."):
    return {"provider": provider, "kind": kind, "text": text}


def attribute(attr_id: str = "interest-folklore", provider: str = "claude", **overrides):
    base = {
        "id": attr_id,
        "category": "interest",
        "label": "Folklore",
        "value": "Likes reading folk tales.",
        "evidence": [evidence(provider)],
        "confidence": 0.7,
        "status": "proposed",
        "visibility": "private",
    }
    base.update(overrides)
    return base


def document(
    extraction_id: uuid.UUID | str,
    provider: str = "claude",
    attributes: list | None = None,
    chunk: tuple[int, int] | None = None,
    unknowns: list[str] | None = None,
):
    source = {
        "provider": provider,
        "generated_at": "2026-01-01T12:00:00Z",
        "extraction_id": str(extraction_id),
    }
    if chunk:
        source["chunk"] = {"index": chunk[0], "total": chunk[1]}
    doc = {
        "schema_version": "1.0",
        "source": source,
        "attributes": [attribute(provider=provider)] if attributes is None else attributes,
    }
    if unknowns is not None:
        doc["unknowns"] = unknowns
    return doc


def as_text(doc: dict, wrap: str = "plain") -> str:
    raw = json.dumps(doc, indent=2)
    if wrap == "fenced":
        return f"Here is what I found:\n\n```json\n{raw}\n```\n\nLet me know if you want more."
    return raw


def fixture_text(path: str, extraction_id: uuid.UUID | str) -> str:
    return (FIXTURES / path).read_text(encoding="utf-8").replace(PLACEHOLDER, str(extraction_id))


def fixture_doc(path: str, extraction_id: uuid.UUID | str) -> dict:
    return json.loads(fixture_text(path, extraction_id))


def clone(doc: dict) -> dict:
    return copy.deepcopy(doc)
