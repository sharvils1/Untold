"""Deterministic text comparison for reconciliation. No models, no network, no randomness."""

import re
import unicodedata
from dataclasses import dataclass

THRESHOLD = 0.6

_STOPWORDS = frozenset(
    "a an the and or of to in on for with is are be as at by it its this that i my me am".split()
)
_NEGATORS = frozenset("not no never dont doesnt isnt arent wont cant cannot without".split())
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True)
class Text:
    """Normalized text: content tokens, and whether a negator was present."""

    tokens: frozenset[str]
    negated: bool
    normalized: str


def _stem(token: str) -> str:
    return (
        token[:-1] if len(token) > 3 and token.endswith("s") and not token.endswith("ss") else token
    )


def normalize(text: str) -> Text:
    folded = unicodedata.normalize("NFKC", text).casefold().replace("'", "").replace("\u2019", "")
    words = _WORD.findall(folded)
    negated = any(w in _NEGATORS for w in words)
    content = [_stem(w) for w in words if w not in _STOPWORDS and w not in _NEGATORS]
    return Text(frozenset(content), negated, " ".join(sorted(content)))


def jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def compatible(a: Text, b: Text) -> bool:
    """Same statement in other words: same polarity and equal or sufficiently overlapping."""
    if a.negated != b.negated:
        return False
    if a.normalized == b.normalized:
        return True
    return jaccard(a.tokens, b.tokens) >= THRESHOLD


def negation_pair(a: Text, b: Text) -> bool:
    """One says it, the other negates it: opposite polarity over mostly the same content."""
    return a.negated != b.negated and jaccard(a.tokens, b.tokens) >= THRESHOLD


def slug(text: str) -> str:
    return "-".join(sorted(normalize(text).tokens)) if normalize(text).tokens else ""


def id_key(category: str, attr_id: str) -> str:
    """The attribute id without its category prefix (`communication-style-direct` -> `direct`)."""
    prefix = category.replace("_", "-") + "-"
    rest = attr_id[len(prefix) :] if attr_id.startswith(prefix) else attr_id
    return rest or attr_id


def label_key(label: str) -> str:
    return slug(label)
