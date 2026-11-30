"""Detects credentials that were pasted by accident. Detection only: matched values are never
returned, logged or stored. Best effort, tuned to avoid blocking ordinary prose."""

import re
from collections.abc import Iterator
from typing import Any

_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),  # OpenAI-style and similar secret keys
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),  # JWT
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),  # AWS access key id
    re.compile(r"\b(?:ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}"),  # GitHub tokens
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),  # Slack tokens
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),  # Google API key
    re.compile(
        r"(?i)\b(?:password|passwd|passphrase|secret|api[_ -]?key|access[_ -]?token"
        r"|auth[_ -]?token)"
        r"\b[\"']?\s*[:=]\s*[\"']?[^\s\"',;]{6,}"
    ),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{20,}"),
    re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]{3,}@"),  # user:password@host
]


def contains_secret(text: str) -> bool:
    return any(p.search(text) for p in _PATTERNS)


def iter_strings(value: Any, limit: int = 100_000) -> Iterator[str]:
    """Every string (keys and values) in a parsed JSON value, iteratively, bounded."""
    stack = [value]
    seen = 0
    while stack and seen < limit:
        item = stack.pop()
        seen += 1
        if isinstance(item, str):
            yield item
        elif isinstance(item, dict):
            for k, v in item.items():
                yield k
                stack.append(v)
        elif isinstance(item, list):
            stack.extend(item)


def document_contains_secret(document: Any) -> bool:
    return any(contains_secret(s) for s in iter_strings(document))
