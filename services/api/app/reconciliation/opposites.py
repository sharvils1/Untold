"""Opposite pairs. Matching is on whole label tokens only, and a negated label has no side."""

from app.reconciliation.compat import normalize

# pair id -> (side A terms, side B terms). Terms are normalized tokens (see compat.normalize).
PAIRS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "introversion": (
        frozenset({"introvert", "introverted", "introversion"}),
        frozenset({"extrovert", "extroverted", "extravert", "extraverted", "extroversion"}),
    ),
    "planning": (frozenset({"planner"}), frozenset({"spontaneou", "spontaneous", "improviser"})),
    "chronotype": (frozenset({"lark", "morning"}), frozenset({"owl", "night"})),
    "outlook": (frozenset({"optimist", "optimistic"}), frozenset({"pessimist", "pessimistic"})),
}


def side_of(label: str) -> tuple[str, str] | None:
    """(pair id, 'a' or 'b') when the label clearly states one side of one pair, else None."""
    text = normalize(label)
    if text.negated:
        return None
    hits = []
    for pair_id, (a, b) in PAIRS.items():
        in_a, in_b = bool(text.tokens & a), bool(text.tokens & b)
        if in_a != in_b:
            hits.append((pair_id, "a" if in_a else "b"))
    return hits[0] if len(hits) == 1 else None
