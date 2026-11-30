"""AI card proposals (spec 07 section B).

The provider is called only from `create`, only after the caller confirmed the exact payload, and
never while a database connection is held. Nothing here writes to an identity table. Logs carry
ids, codes and durations, never claim text, model output or proposal text.
"""

import logging
import uuid
from typing import Any

from app.auth.verifier import AuthUser
from app.cards import ai_repository, engine, proposals, repository
from app.cards import service as cards
from app.cards.ai_schemas import (
    AcceptIn,
    AcceptOut,
    CreateIn,
    CreateOut,
    DecisionOut,
    ExistingCard,
    PreviewIn,
    PreviewOut,
    ProposalList,
    ProposalOut,
    QuotaOut,
)
from app.db.pool import Database
from app.errors import ApiError
from app.identity import service as identity
from app.imagegen import limits
from app.imagegen.dependency import AIContext
from app.imagegen.provider import ProviderError

log = logging.getLogger("app.cards.ai")


def _quota(snap: dict[str, limits.Quota]) -> dict[str, QuotaOut]:
    return {k: QuotaOut(limit=q.limit, used=q.used, left=q.left) for k, q in snap.items()}


def _require_text(ai: AIContext) -> None:
    if not ai.text_available or ai.provider is None:
        raise ApiError("not_configured", "AI card wording is not set up on this server.", 503)


def _selection(state: identity.IdentityState, ids: list[uuid.UUID]) -> list[dict[str, Any]]:
    live = {a.id: a for a in state.attributes}
    if len(set(ids)) != len(ids) or any(i not in live for i in ids):
        raise ApiError(
            "claims_unavailable",
            "One of the chosen statements is no longer part of your identity.",
            422,
        )
    return [live[i].model_dump() for i in ids]


def _out(row: dict[str, Any], existing: dict[str, dict[str, Any]], baseline: bool) -> ProposalOut:
    content = row["content"]
    card = existing.get(row["concept_key"])
    return ProposalOut(
        id=row["id"], status=row["status"], identity_revision=row["identity_revision"],
        provider=row["provider"], model=row["model"],
        instruction_version=row["instruction_version"], content=content,
        content_hash=row["content_hash"],
        baseline=engine.compose(content["claims"], engine.LENS_SELECTION, 0, row["concept_key"])
        if baseline else None,
        existing_card=ExistingCard(id=card["id"], version=card["version"]) if card else None,
        card_id=row["card_id"], created_at=row["created_at"], decided_at=row["decided_at"],
    )  # fmt: skip


def preview(database: Database, user: AuthUser, ai: AIContext, body: PreviewIn) -> PreviewOut:
    with database.session(user) as conn:
        state = identity.identity_state(conn, user.user_id)
        attributes = _selection(state, body.attribute_ids)
        snap = limits.snapshot(conn, user.user_id, "text", ai.settings)
    payload, _ = proposals.payload_for(attributes)
    return PreviewOut(
        identity_revision=state.revision,
        instructions=proposals.INSTRUCTIONS,
        payload=payload,
        payload_hash=proposals.payload_hash(payload),
        provider=getattr(ai.provider, "name", "none"),
        model=ai.settings.openai_text_model if ai.text_available else None,
        available=ai.text_available,
        quota=_quota(snap),
    )


def create(database: Database, user: AuthUser, ai: AIContext, body: CreateIn) -> CreateOut:
    _require_text(ai)
    provider = ai.provider
    assert provider is not None and provider.text_model is not None
    uid = user.user_id
    # 1. Check what the user confirmed against what would be sent now; reserve the attempt.
    with database.session(user) as conn:
        state = identity.identity_state(conn, uid)
        if body.expected_identity_revision != state.revision:
            raise ApiError(
                "stale_identity",
                "Your identity changed since you opened this. Nothing was sent. Reload to see it.",
                409,
            )
        attributes = _selection(state, body.attribute_ids)
        payload, claims = proposals.payload_for(attributes)
        if proposals.payload_hash(payload) != body.payload_hash:
            raise ApiError(
                "payload_changed",
                "What would be sent is not what you confirmed. Nothing was sent. Look again.",
                409,
            )
        reservation = limits.reserve(conn, uid, "text", provider.text_model, ai.settings)
    # 2. Call the provider with no connection held.
    aliases = [p["alias"] for p in payload["claims"]]
    try:
        result = provider.structured_text(
            proposals.INSTRUCTIONS, payload, "card_proposals", proposals.response_schema(aliases)
        )
    except ProviderError as e:
        with database.session(user) as conn:
            limits.finish(conn, reservation, "released" if e.code != "invalid_output" else "failed")
        log.warning("proposal failed code=%s attempts=%d", e.code, e.attempts)
        raise ApiError(e.code, e.message, e.status) from None
    # 3. Validate everything the model said; keep only what is grounded.
    key = engine.concept_key(c["attribute_id"] for c in claims)
    attribute_ids = [uuid.UUID(c["attribute_id"]) for c in claims]
    kept, rejected = proposals.validate_all(result.data, claims, key)
    with database.session(user) as conn:
        limits.finish(conn, reservation, "succeeded")
        ids = [
            ai_repository.insert(
                conn, uid, concept_key=key, attribute_ids=attribute_ids,
                identity_revision=state.revision, identity_hash=state.content_hash,
                provider=provider.name, model=result.model, request_id=result.request_id,
                instruction_version=proposals.INSTRUCTION_VERSION,
                payload_hash=body.payload_hash, content=content,
                content_hash=engine.content_hash(content), usage=result.usage,
            )
            for content in kept
        ]  # fmt: skip
        rows = [ai_repository.get(conn, uid, i) for i in ids]
        existing = {r["concept_key"]: r for r in repository.list_cards(conn, uid)}
        snap = limits.snapshot(conn, uid, "text", ai.settings)
    log.info("proposals made kept=%d rejected=%d", len(kept), len(rejected))
    return CreateOut(
        proposals=[_out(r, existing, True) for r in rows if r is not None],
        rejected=rejected,
        quota=_quota(snap),
    )


def list_proposals(database: Database, user: AuthUser, status: str | None) -> ProposalList:
    with database.session(user) as conn:
        rows = ai_repository.list_by_status(conn, user.user_id, status)
        existing = {r["concept_key"]: r for r in repository.list_cards(conn, user.user_id)}
    return ProposalList(proposals=[_out(r, existing, True) for r in rows])


def _own(conn, uid, proposal_id, lock=False) -> dict[str, Any]:
    row = ai_repository.get(conn, uid, proposal_id, lock=lock)
    if row is None:
        raise ApiError("not_found", "Proposal not found.", 404)
    return row


def get_proposal(database: Database, user: AuthUser, proposal_id: uuid.UUID) -> ProposalOut:
    with database.session(user) as conn:
        row = _own(conn, user.user_id, proposal_id)
        existing = {r["concept_key"]: r for r in repository.list_cards(conn, user.user_id)}
    return _out(row, existing, True)


def accept(database: Database, user: AuthUser, proposal_id: uuid.UUID, body: AcceptIn) -> AcceptOut:
    uid = user.user_id
    with database.session(user) as conn:
        state = identity.identity_state(conn, uid, lock=True)
        row = _own(conn, uid, proposal_id, lock=True)
        if row["status"] != "proposed":
            raise ApiError("proposal_decided", "You already decided on this proposal.", 409)
        content = dict(row["content"])
        live = {str(a.id): a.model_dump() for a in state.attributes}
        for claim in content["claims"]:
            current = live.get(claim["attribute_id"])
            if current is None or engine.claim_entry(current) != claim:
                raise ApiError(
                    "stale_proposal",
                    "Your identity changed after this was written. Ask the mirror again.",
                    409,
                )
        edited = False
        if body.title is not None:
            content["title"] = cards.user_text(body.title, "Title", engine.TITLE_MAX)
            content["title_source"] = "user"
            edited = True
        if body.description is not None:
            content["description"] = cards.user_text(
                body.description, "Description", engine.DESCRIPTION_MAX
            )
            content["description_source"] = "user"
            edited = True
        meta = (state.revision, state.content_hash, state.snapshot_id)
        owned = {r["concept_key"]: r for r in repository.list_cards(conn, uid)}
        card = owned.get(row["concept_key"])
        if card is None:
            if len(owned) >= engine.MAX_CARDS:
                raise ApiError(
                    "card_limit",
                    "You have as many cards as the studio can hold. Delete one to make room.",
                    409,
                )
            card_id = repository.insert_card(conn, uid, row["concept_key"], engine.LENS_SELECTION)
            revision = 1
        else:
            if body.expected_version is None:
                raise ApiError(
                    "expected_version_required",
                    "You already have a card for these statements. Send its version.",
                    422,
                )
            cards.locked_card(conn, uid, card["id"], body.expected_version)
            card_id, revision = card["id"], card["current_revision"] + 1
        provenance = {
            "proposal_id": str(proposal_id), "provider": row["provider"], "model": row["model"],
            "request_id": row["request_id"], "instruction_version": row["instruction_version"],
            "payload_hash": row["payload_hash"],
        }  # fmt: skip
        cards.write_revision(conn, uid, card_id, revision, "ai_edited" if edited else "ai_proposed",
                             meta, content, provenance)  # fmt: skip
        if card is not None and not repository.bump(conn, uid, card_id, body.expected_version):
            raise ApiError("stale_card", "This card changed somewhere else. Reload.", 409)
        ai_repository.accept(conn, uid, proposal_id, card_id)
        saved = repository.get_card(conn, uid, card_id)
        decided = ai_repository.get(conn, uid, proposal_id)
        existing = {r["concept_key"]: r for r in repository.list_cards(conn, uid)}
    assert saved is not None and decided is not None
    live_out = {str(a.id): a for a in state.attributes}
    return AcceptOut(card=cards._out(saved, live_out), proposal=_out(decided, existing, False))


def reject(database: Database, user: AuthUser, proposal_id: uuid.UUID) -> DecisionOut:
    with database.session(user) as conn:
        row = _own(conn, user.user_id, proposal_id, lock=True)
        if row["status"] != "proposed":
            raise ApiError("proposal_decided", "You already decided on this proposal.", 409)
        ai_repository.reject(conn, user.user_id, proposal_id)
    return DecisionOut(status="rejected")
