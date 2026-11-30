"""Reconciliation use cases (spec 04). Runs are explicit, versioned and immutable; decisions are
append-only. Nothing here changes a discovery, an identity attribute or a visibility, and nothing
is logged from labels, values or evidence."""

import uuid
from dataclasses import dataclass

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.reconciliation import repository
from app.reconciliation.engine import (
    ALGORITHM_VERSION,
    Observation,
    input_fingerprint,
    not_observed_by,
    reconcile,
)
from app.reconciliation.schemas import (
    ClaimOut,
    DecisionIn,
    DecisionOut,
    GroupOut,
    NotMentionedOut,
    ProposedOut,
    ReconciliationView,
    RunOut,
    RunResult,
    Summary,
)
from app.review.schemas import EvidenceOut
from app.review.service import clean_text

_REASONS = {
    "agreement": "Two or more sources say the same thing, possibly in different words.",
    "variation": "Sources describe this differently, but the descriptions do not rule each other "
    "out. You can keep one, or keep several.",
    "contradiction": "Sources say things that cannot both be true. The mirror does not choose for "
    "you.",
}


_ONE_SOURCE = (
    "Only one source has been brought back, so there is nothing to compare yet. A second "
    "perspective is needed before anything can agree or conflict."
)
_NOT_MENTIONED = (
    "Only one source mentioned this. The others did not say anything about it, which is not a "
    "disagreement."
)


def _reason(kind: str, source_count: int) -> str:
    if kind == "unique":
        return _ONE_SOURCE if source_count < 2 else _NOT_MENTIONED
    return _REASONS[kind]


def _run_out(row: dict) -> RunOut:
    return RunOut(
        id=row["id"],
        version=row["version"],
        algorithm_version=row["algorithm_version"],
        source_count=row["source_count"],
        observation_count=row["observation_count"],
        created_at=row["created_at"],
    )


def _sources(observations: list[Observation]) -> dict[str, tuple[str, bool]]:
    return {o.extraction_id: (o.provider, o.extraction_complete) for o in observations}


def _empty_view(observations: list[Observation], run: dict | None, stale: bool):
    sources = _sources(observations)
    return ReconciliationView(
        run=_run_out(run) if run else None,
        stale=stale,
        eligible_observations=len(observations),
        sources=[
            {"extraction_id": e, "provider": p, "complete": c}
            for e, (p, c) in sorted(sources.items(), key=lambda kv: (kv[1][0], kv[0]))
        ],
        single_source=len(sources) < 2,
        summary=Summary(),
        groups=[],
    )


def _current_decision(rows: list[dict], fingerprint: str) -> tuple[dict | None, bool]:
    """The newest decision for this exact group content, and whether older ones no longer apply."""
    matching = [r for r in rows if r["group_fingerprint"] == fingerprint]
    outdated = any(r["group_fingerprint"] != fingerprint for r in rows)
    return (matching[-1] if matching else None), (outdated and not matching)


def _groups(conn, user_id, run: dict, observations: list[Observation]) -> list[GroupOut]:
    rows = repository.run_groups(conn, user_id, run["id"])
    members = repository.members(conn, user_id, [r["id"] for r in rows])
    decisions = repository.decisions_for(conn, user_id, sorted({r["group_key"] for r in rows}))
    sources = _sources(observations)
    by_group: dict[uuid.UUID, list[dict]] = {}
    for m in members:
        by_group.setdefault(m["group_id"], []).append(m)
    out: list[GroupOut] = []
    for r in rows:
        claims = [
            ClaimOut(
                discovery_id=m["discovery_id"],
                extraction_id=m["extraction_id"],
                provider=m["provider"],
                label=m["label"],
                value=m["value"],
                basis=m["basis"],
                confidence=m["confidence"],
                discovery_status=m["discovery_status"],
                evidence=[EvidenceOut(**e) for e in m["evidence"]],
            )
            for m in by_group.get(r["id"], [])
        ]
        proposed = None
        if r["proposed_discovery_id"]:
            p = next(c for c in claims if c.discovery_id == r["proposed_discovery_id"])
            proposed = ProposedOut(discovery_id=p.discovery_id, label=p.label, value=p.value)
        current, outdated = _current_decision(
            [d for d in decisions if d["group_key"] == r["group_key"]], r["group_fingerprint"]
        )
        missing = not_observed_by({str(c.extraction_id) for c in claims}, sources)
        out.append(
            GroupOut(
                id=r["id"],
                group_key=r["group_key"],
                kind=r["kind"],
                category=r["category"],
                basis=r["basis"],
                confidence=r["confidence"],
                independent_providers=r["independent_providers"],
                ambiguity=list(r["ambiguity"]),
                reason=_reason(r["kind"], len(sources)),
                proposed=proposed,
                claims=claims,
                not_mentioned_by=[NotMentionedOut(provider=p, extraction_id=e) for p, e in missing],
                decision=DecisionOut(
                    id=current["id"],
                    action=current["action"],
                    chosen_discovery_ids=current["chosen_discovery_ids"],
                    label=current["edited_label"],
                    value=current["edited_value"],
                    decided_at=current["created_at"],
                )
                if current
                else None,
                previous_decision_outdated=outdated,
            )
        )
    return out


def _summary(groups: list[GroupOut]) -> Summary:
    s = Summary()
    for g in groups:
        setattr(s, g.kind, getattr(s, g.kind) + 1)
        if g.decision is None:
            s.undecided += 1
        elif g.decision.action == "defer":
            s.deferred += 1
        else:
            s.decided += 1
    return s


def get_latest(database: Database, user: AuthUser) -> ReconciliationView:
    with database.session(user) as conn:
        observations = repository.eligible_observations(conn, user.user_id)
        run = repository.latest_run(conn, user.user_id)
        if run is None:
            return _empty_view(observations, None, False)
        if run["input_fingerprint"] != input_fingerprint(observations):
            return _empty_view(observations, run, True)
        groups = _groups(conn, user.user_id, run, observations)
    view = _empty_view(observations, run, False)
    view.groups = groups
    view.summary = _summary(groups)
    return view


def create_run(database: Database, user: AuthUser) -> RunResult:
    with database.session(user) as conn:
        repository.lock_user(conn, user.user_id)
        observations = repository.eligible_observations(conn, user.user_id)
        if not observations:
            raise ApiError(
                "nothing_to_reconcile",
                "There is nothing to reconcile yet. Bring back a reply from an assistant first.",
                422,
            )
        fingerprint = input_fingerprint(observations)
        latest = repository.latest_run(conn, user.user_id)
        if latest and latest["input_fingerprint"] == fingerprint:
            return RunResult(status="unchanged", run=_run_out(latest))
        groups = reconcile(observations)
        run = repository.insert_run(
            conn,
            user.user_id,
            (latest["version"] if latest else 0) + 1,
            ALGORITHM_VERSION,
            fingerprint,
            len(_sources(observations)),
            len(observations),
        )
        repository.insert_groups(conn, user.user_id, run["id"], groups)
    return RunResult(status="created", run=_run_out(run))


def _no_extras(body: DecisionIn, *, allow_choice: bool, allow_text: bool) -> None:
    if (body.chosen_discovery_ids and not allow_choice) or (
        (body.label is not None or body.value is not None) and not allow_text
    ):
        raise ApiError("invalid_request", "That choice does not fit this action.", 422)


def decide(database: Database, user: AuthUser, group_id: uuid.UUID, body: DecisionIn) -> GroupOut:
    with database.session(user) as conn:
        repository.lock_user(conn, user.user_id)
        observations = repository.eligible_observations(conn, user.user_id)
        latest = repository.latest_run(conn, user.user_id)
        if (
            latest is None
            or latest["id"] != body.run_id
            or latest["input_fingerprint"] != input_fingerprint(observations)
        ):
            raise ApiError(
                "stale_run",
                "Your discoveries changed since this reconciliation. Reconcile again before "
                "deciding. Nothing was saved.",
                409,
            )
        group = repository.group_by_id(conn, user.user_id, group_id)
        if group is None or group["run_id"] != body.run_id:
            raise ApiError("not_found", "Group not found.", 404)
        existing = repository.decisions_for(conn, user.user_id, [group["group_key"]])
        current, _ = _current_decision(existing, group["group_fingerprint"])
        if (current["id"] if current else None) != body.expected_decision_id:
            raise ApiError(
                "decision_changed",
                "This group was decided somewhere else since you opened it. Nothing was saved. "
                "Reload to see the latest decision.",
                409,
            )
        rows = repository.members(conn, user.user_id, [group_id])
        member_ids = [m["discovery_id"] for m in rows]
        kind = group["kind"]
        chosen = list(dict.fromkeys(body.chosen_discovery_ids))
        label = value = None

        if body.action == "accept":
            _no_extras(body, allow_choice=True, allow_text=False)
            if not chosen and kind in ("agreement", "unique"):
                chosen = [
                    r["proposed_discovery_id"]
                    for r in repository.run_groups(conn, user.user_id, body.run_id)
                    if r["id"] == group_id
                ]
            if len(chosen) != 1:
                raise ApiError("choice_required", "Choose exactly one statement to accept.", 422)
        elif body.action == "keep_multiple":
            _no_extras(body, allow_choice=True, allow_text=False)
            if kind not in ("contradiction", "variation"):
                raise ApiError(
                    "invalid_request", "Only differing statements can be kept together.", 422
                )
            if len(chosen) < 2:
                raise ApiError("choice_required", "Choose at least two statements to keep.", 422)
        elif body.action == "edit":
            _no_extras(body, allow_choice=False, allow_text=True)
            label = clean_text(body.label, "Label", 80)
            value = clean_text(body.value, "Value", 400)
        else:
            _no_extras(body, allow_choice=False, allow_text=False)
            chosen = []
        if not set(chosen) <= set(member_ids):
            raise ApiError("invalid_choice", "That statement is not part of this group.", 422)

        repository.insert_decision(
            conn, user.user_id, body.run_id, group, body.action, chosen, member_ids, label, value
        )
        groups = _groups(conn, user.user_id, latest, observations)
    return next(g for g in groups if g.id == group_id)


@dataclass(frozen=True)
class PromotionSource:
    """Read-only facts the identity module needs to decide whether a decision can be promoted."""

    group_id: uuid.UUID
    run_id: uuid.UUID
    group_key: str
    kind: str
    category: str
    basis: str
    confidence: float | None
    members: list[dict]  # discovery_id, label, value, basis, confidence, discovery_status
    decision: dict | None  # id, action, chosen_discovery_ids, edited_label, edited_value
    latest_run_id: uuid.UUID | None
    stale: bool


def promotion_source(conn, user_id: uuid.UUID, group_id: uuid.UUID) -> PromotionSource | None:
    """Facts about one group for promotion, or None when it is not the caller's. Writes nothing.
    Member discoveries are share-locked for the rest of the transaction."""
    group = repository.group_by_id(conn, user_id, group_id)
    if group is None:
        return None
    row = next(
        r for r in repository.run_groups(conn, user_id, group["run_id"]) if r["id"] == group_id
    )
    latest = repository.latest_run(conn, user_id)
    observations = repository.eligible_observations(conn, user_id)
    stale = latest is None or latest["input_fingerprint"] != input_fingerprint(observations)
    repository.lock_members(conn, user_id, group_id)
    members = repository.members(conn, user_id, [group_id])
    existing = repository.decisions_for(conn, user_id, [group["group_key"]])
    current, _ = _current_decision(existing, group["group_fingerprint"])
    return PromotionSource(
        group_id=group_id,
        run_id=group["run_id"],
        group_key=group["group_key"],
        kind=group["kind"],
        category=row["category"],
        basis=row["basis"],
        confidence=row["confidence"],
        members=[
            {
                "discovery_id": m["discovery_id"],
                "label": m["label"],
                "value": m["value"],
                "basis": m["basis"],
                "confidence": m["confidence"],
                "discovery_status": m["discovery_status"],
            }
            for m in members
        ],
        decision=None
        if current is None
        else {
            "id": current["id"],
            "action": current["action"],
            "chosen_discovery_ids": list(current["chosen_discovery_ids"]),
            "edited_label": current["edited_label"],
            "edited_value": current["edited_value"],
        },
        latest_run_id=latest["id"] if latest else None,
        stale=stale,
    )


def lock_user(conn, user_id: uuid.UUID) -> None:
    """Serialize with reconciliation runs and decisions of this user for the transaction."""
    repository.lock_user(conn, user_id)
