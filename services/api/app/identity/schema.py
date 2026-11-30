"""Access to the canonical identity schema (`packages/identity-schema/identity.schema.json`).

The JSON file is the single source of truth (spec 02). Other modules read the version and the
limits from here instead of repeating them.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any

SCHEMA_PATH = (
    Path(__file__).resolve().parents[4] / "packages" / "identity-schema" / "identity.schema.json"
)


@cache
def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def schema_version() -> str:
    return load_schema()["properties"]["schema_version"]["const"]
