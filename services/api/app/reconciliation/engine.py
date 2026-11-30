"""Cross-source reconciliation as a pure function (spec 04).

No database, no clock, no randomness, no model. The same observations in any order give the same
groups. The engine never writes a value: a proposal is the verbatim label and value of one claim.
"""

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field

from app.reconciliation.compat import (
    Text,
    compatible,
    id_key,
    label_key,
    negation_pair,
    normalize,
)
from app.reconciliation.opposites import side_of

ALGORITHM_VERSION = "1"
KINDS = ("contradiction", "variation", "agreement", "unique")
_KIND_RANK = {k: i for i, k in enumerate(KINDS)}
_BASIS_RANK = {"explicit": 0, "mixed": 1, "inferred": 2}
LOW_CONFIDENCE = 0.5


@dataclass(frozen=True)
class Observation:
    discovery_id: str
    extraction_id: str
    provider: str
    extraction_complete: bool
    category: str
    attr_id: str
    label: str
    value: str
    basis: str  # explicit | mixed | inferred
    confidence: float


@dataclass(frozen=True)
class Group:
    group_key: str
    kind: str
    category: str
    pair_id: str | None
    basis: str
    confidence: float | None
    independent_providers: int
    ambiguity: tuple[str, ...]
    proposed_discovery_id: str | None
    claims: tuple[Observation, ...]
    group_fingerprint: str


@dataclass
class _UnionFind:
    parent: list[int] = field(default_factory=list)

    def add(self) -> int:
        self.parent.append(len(self.parent))
        return len(self.parent) - 1

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _sort_key(o: Observation) -> tuple:
    return (o.category, o.provider, o.extraction_id, o.discovery_id)


def _digest(payload: object) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def input_fingerprint(observations: list[Observation]) -> str:
    rows = sorted(
        [o.discovery_id, o.extraction_id, o.provider, o.category, o.attr_id, o.label, o.value,
         o.basis, round(o.confidence, 6)]
        for o in observations
    )  # fmt: skip
    return _digest([ALGORITHM_VERSION, rows])


def group_basis(claims: tuple[Observation, ...] | list[Observation]) -> str:
    kinds = {c.basis for c in claims}
    if kinds == {"explicit"}:
        return "explicit"
    if kinds == {"inferred"}:
        return "inferred"
    return "mixed"


def _best(claims: list[Observation]) -> Observation:
    return min(
        claims,
        key=lambda c: (
            -c.confidence,
            _BASIS_RANK[c.basis],
            c.provider,
            c.extraction_id,
            c.discovery_id,
        ),
    )


def _clusters(claims: list[Observation], texts: dict[str, Text]) -> int:
    """Number of compatibility clusters among claim values (transitive)."""
    uf = _UnionFind()
    ids = [uf.add() for _ in claims]
    for i in range(len(claims)):
        for j in range(i + 1, len(claims)):
            if compatible(texts[claims[i].discovery_id], texts[claims[j].discovery_id]):
                uf.union(ids[i], ids[j])
    return len({uf.find(i) for i in ids})


def _has_negation_pair(claims: list[Observation], texts: dict[str, Text]) -> bool:
    for i in range(len(claims)):
        for j in range(i + 1, len(claims)):
            a, b = claims[i], claims[j]
            if a.extraction_id != b.extraction_id and negation_pair(
                texts[a.discovery_id], texts[b.discovery_id]
            ):
                return True
    return False


def reconcile(observations: list[Observation]) -> list[Group]:
    obs = sorted(observations, key=_sort_key)
    if not obs:
        return []
    texts = {o.discovery_id: normalize(o.value) for o in obs}
    uf = _UnionFind()
    nodes = [uf.add() for _ in obs]

    # 1. Same canonical attribute: shared id key or label key, within one category.
    seen: dict[tuple[str, str, str], int] = {}
    for n, o in zip(nodes, obs, strict=True):
        links = [("id", id_key(o.category, o.attr_id))]
        lk = label_key(o.label)
        if lk:
            links.append(("label", lk))
        for kind, key in links:
            token = (o.category, kind, key)
            if token in seen:
                uf.union(seen[token], n)
            else:
                seen[token] = n

    # 2. Opposite pairs: only when one source states a side and another source states the other.
    sided: dict[tuple[str, str], list[tuple[int, str, str]]] = defaultdict(list)
    for n, o in zip(nodes, obs, strict=True):
        side = side_of(o.label)
        if side:
            sided[(o.category, side[0])].append((n, side[1], o.extraction_id))
    pair_nodes: dict[int, str] = {}
    for (_category, pair_id), items in sorted(sided.items()):
        a = {src for _, s, src in items if s == "a"}
        b = {src for _, s, src in items if s == "b"}
        if any(x != y for x in a for y in b):
            for n, _, _ in items:
                uf.union(items[0][0], n)
                pair_nodes[n] = pair_id

    components: dict[int, list[int]] = defaultdict(list)
    for n in nodes:
        components[uf.find(n)].append(n)

    groups = [_build(sorted(m), obs, texts, pair_nodes) for m in components.values()]
    return sorted(groups, key=lambda g: (_KIND_RANK[g.kind], g.category, g.group_key))


def _build(
    members: list[int],
    obs: list[Observation],
    texts: dict[str, Text],
    pair_nodes: dict[int, str],
) -> Group:
    claims = [obs[n] for n in members]  # already in canonical order
    category = claims[0].category
    pairs = sorted({pair_nodes[n] for n in members if n in pair_nodes})
    pair_id = pairs[0] if pairs else None
    if pair_id:
        key = f"{category}/pair:{pair_id}"
    else:
        key = f"{category}/{min(id_key(c.category, c.attr_id) for c in claims)}"

    sources = {c.extraction_id for c in claims}
    providers = {c.provider for c in claims}
    ambiguity: set[str] = set()
    if len(sources) == 1:
        kind = "unique"
        if _clusters(claims, texts) > 1:
            ambiguity.add("internal_difference")
    elif pair_id or _has_negation_pair(claims, texts):
        kind = "contradiction"
    else:
        kind = "agreement" if _clusters(claims, texts) == 1 else "variation"

    best = _best(claims)
    basis = group_basis(claims)
    if best.confidence < LOW_CONFIDENCE:
        ambiguity.add("low_confidence")
    if basis == "inferred":
        ambiguity.add("inferred_only")
    if kind == "agreement" and len(providers) == 1:
        ambiguity.add("same_provider_only")
    if any(not c.extraction_complete for c in claims):
        ambiguity.add("incomplete_source")

    confidence: float | None = None
    proposed: str | None = None
    if kind == "agreement":
        mean = sum(sorted(c.confidence for c in claims)) / len(claims)
        confidence = round(min(1.0, mean + 0.1 * (len(providers) - 1)), 3)
        proposed = best.discovery_id
    elif kind == "unique":
        confidence = round(best.confidence, 3)
        proposed = best.discovery_id

    fingerprint = _digest(
        [ALGORITHM_VERSION, key, kind, sorted([c.discovery_id, c.label, c.value] for c in claims)]
    )
    return Group(
        group_key=key,
        kind=kind,
        category=category,
        pair_id=pair_id,
        basis=basis,
        confidence=confidence,
        independent_providers=len(providers),
        ambiguity=tuple(sorted(ambiguity)),
        proposed_discovery_id=proposed,
        claims=tuple(claims),
        group_fingerprint=fingerprint,
    )


def not_observed_by(
    group_sources: set[str], all_sources: dict[str, tuple[str, bool]]
) -> list[tuple[str, str]]:
    """(provider, extraction_id) of complete sources that made no claim in the group.

    Absence is information, not disagreement: this never changes a group's kind."""
    return sorted(
        (provider, extraction_id)
        for extraction_id, (provider, complete) in all_sources.items()
        if complete and extraction_id not in group_sources
    )
