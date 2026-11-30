"""Finds the JSON object in whatever the user pasted.

Tolerates Markdown code fences and prose around the JSON (spec 03). Never repairs broken JSON:
trailing commas and the like are reported, not guessed. Never raises: returns a dict or ParseError.
"""

import json
import re
from dataclasses import dataclass

MAX_CANDIDATES = 20
_FENCE = re.compile(r"```[A-Za-z0-9_-]*[ \t]*\r?\n?(.*?)```", re.DOTALL)
_KEYS = ("schema_version", "source", "attributes")


@dataclass(frozen=True)
class ParseError:
    code: str  # empty | no_json_found | invalid_json | not_an_object | too_deep
    message: str


_MESSAGES = {
    "empty": "Nothing was pasted. Paste the assistant's whole answer.",
    "no_json_found": (
        "No JSON object was found in what you pasted. Ask the assistant to reply with the JSON "
        "only, then paste that reply."
    ),
    "invalid_json": (
        "The JSON could not be read. It may have been cut off, or contain a trailing comma or a "
        "missing quote. Ask the assistant to send it again as valid JSON."
    ),
    "not_an_object": "The pasted JSON must be one object, not a list or a single value.",
    "too_deep": "The pasted JSON is nested too deeply to be an UNTOLD response.",
}


def _error(code: str) -> ParseError:
    return ParseError(code, _MESSAGES[code])


MAX_ATTEMPTS = 200


def _embedded_objects(text: str) -> tuple[list[dict], bool]:
    """JSON objects embedded in prose: try to decode at each `{`, skipping past each success. An
    unmatched `{` in the prose only costs one failed attempt. Returns (objects, saw_too_deep)."""
    decoder = json.JSONDecoder()
    objects: list[dict] = []
    too_deep = False
    pos = text.find("{")
    attempts = 0
    while pos != -1 and attempts < MAX_ATTEMPTS:
        attempts += 1
        try:
            value, end = decoder.raw_decode(text, pos)
        except RecursionError:
            too_deep = True
            pos = text.find("{", pos + 1)
            continue
        except ValueError:
            pos = text.find("{", pos + 1)
            continue
        if isinstance(value, dict):
            objects.append(value)
        pos = text.find("{", end)
    return objects, too_deep


def extract_json(text: str) -> dict | ParseError:
    if not isinstance(text, str) or not text.strip():
        return _error("empty")
    stripped = text.strip()
    candidates: list[str] = [stripped]
    candidates += [m.group(1).strip() for m in _FENCE.finditer(text)][:MAX_CANDIDATES]

    objects: list[dict] = []
    failure: str | None = None
    saw_brace = "{" in text
    embedded, deep = _embedded_objects(text)
    if deep:
        failure = "too_deep"
    seen: set[str] = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        try:
            value = json.loads(candidate)
        except RecursionError:
            failure = failure or "too_deep"
            continue
        except ValueError:
            continue
        if isinstance(value, dict):
            objects.append(value)
        elif candidate is stripped or candidate == stripped:
            failure = failure or "not_an_object"
    # Embedded fragments only count when they look like a document, so the pieces of a truncated
    # response (an inner `source` object, say) are never mistaken for the whole.
    objects += [o for o in embedded if any(k in o for k in _KEYS)]
    for obj in objects:
        if any(k in obj for k in _KEYS):
            return obj
    if objects:
        return objects[0]
    if failure:
        return _error(failure)
    return _error("invalid_json" if saw_brace else "no_json_found")
