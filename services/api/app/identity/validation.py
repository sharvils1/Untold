"""Validation of identity documents against the canonical schema (spec 02), returning plain-language
issues with JSON paths. Messages never include the submitted values.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from app.identity.schema import load_schema

MAX_ISSUES = 20
MAX_DEPTH = 8


@dataclass(frozen=True)
class Issue:
    path: str  # JSON pointer, "" for the document root
    message: str


@cache
def _validator() -> Draft202012Validator:
    return Draft202012Validator(load_schema())


def _pointer(parts: Any) -> str:
    return "".join(f"/{p}" for p in parts)


def _describe(e: ValidationError) -> str:
    v, ctx = e.validator, e.validator_value
    if v == "required":
        missing = [p for p in ctx if p not in e.instance] if isinstance(e.instance, dict) else ctx
        return "is missing " + ", ".join(f"`{m}`" for m in missing)
    if v == "additionalProperties":
        return "has a field that is not part of the format"
    if v == "enum":
        return "must be one of: " + ", ".join(str(x) for x in ctx)
    if v == "const":
        return f"must be {ctx!r}"
    if v == "type":
        return f"must be {ctx if isinstance(ctx, str) else ' or '.join(ctx)}"
    if v == "maxLength":
        return f"must be at most {ctx} characters"
    if v == "minLength":
        return f"must be at least {ctx} character" + ("" if ctx == 1 else "s")
    if v == "maxItems":
        return f"must have at most {ctx} items"
    if v == "minItems":
        return f"must have at least {ctx} item" + ("" if ctx == 1 else "s")
    if v == "maximum":
        return f"must be at most {ctx}"
    if v == "minimum":
        return f"must be at least {ctx}"
    if v == "pattern":
        return "has an unexpected format"
    if v == "format":
        return f"must be a valid {ctx}"
    return "is not valid"


def depth(value: Any, limit: int = MAX_DEPTH + 1) -> int:
    """Nesting depth of a parsed JSON value, iteratively, stopping once `limit` is exceeded."""
    deepest = 0
    stack: list[tuple[Any, int]] = [(value, 1)]
    while stack:
        item, d = stack.pop()
        deepest = max(deepest, d)
        if deepest > limit:
            return deepest
        if isinstance(item, dict):
            stack.extend((v, d + 1) for v in item.values() if isinstance(v, (dict, list)))
        elif isinstance(item, list):
            stack.extend((v, d + 1) for v in item if isinstance(v, (dict, list)))
    return deepest


def validate_document(document: Any) -> list[Issue]:
    """Schema v1.0 plus the rules JSON Schema cannot express. Empty list means valid."""
    if not isinstance(document, dict):
        return [Issue("", "must be a JSON object")]
    errors = sorted(
        _validator().iter_errors(document), key=lambda e: list(map(str, e.absolute_path))
    )
    if errors:
        # `anyOf`-style noise is not used by the schema, so every error is already specific.
        return [Issue(_pointer(e.absolute_path), _describe(e)) for e in errors[:MAX_ISSUES]]

    issues: list[Issue] = []
    source = document["source"]
    try:
        datetime.fromisoformat(source["generated_at"])
    except ValueError:
        issues.append(Issue("/source/generated_at", "must be a valid date-time"))
    try:
        uuid.UUID(source["extraction_id"])
    except ValueError:
        issues.append(Issue("/source/extraction_id", "must be a valid uuid"))
    chunk = source.get("chunk")
    if chunk and chunk["index"] > chunk["total"]:
        issues.append(Issue("/source/chunk/index", "must not be greater than the chunk total"))
    seen: set[str] = set()
    for i, attr in enumerate(document["attributes"]):
        if attr["id"] in seen:
            issues.append(Issue(f"/attributes/{i}/id", "repeats an earlier attribute id"))
        seen.add(attr["id"])
        for j, ev in enumerate(attr["evidence"]):
            if ev["provider"] != source["provider"]:
                issues.append(
                    Issue(
                        f"/attributes/{i}/evidence/{j}/provider",
                        "must match the provider of the whole response",
                    )
                )
    return issues[:MAX_ISSUES]


def classify_basis(evidence: list[dict]) -> str:
    """`explicit` when every evidence item is a quote or observation, `inferred` when every item is
    an inference, `mixed` otherwise. Inferred and mixed attributes are never shown as facts."""
    kinds = {e["kind"] for e in evidence}
    if kinds <= {"quote", "observation"}:
        return "explicit"
    if kinds == {"inference"}:
        return "inferred"
    return "mixed"
