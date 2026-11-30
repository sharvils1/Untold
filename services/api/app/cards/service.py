"""Card use cases (spec 06).

Nothing here writes to an identity table. Every write takes the per-user identity lock so that the
identity revision a card records is the one that was read. Logs never contain card or claim text.
"""

import uuid
from typing import Any

from app.auth.verifier import AuthUser
from app.cards import engine, repository
from app.cards.schemas import (
    CardList,
    CardOut,
    ClaimProvenance,
    DeleteOut,
    EditIn,
    GenerateIn,
    GenerateOut,
    Provenance,
    RegenerateIn,
    RegenerateOut,
    RevisionOut,
    RevisionSummary,
)
from app.db.pool import Database
from app.errors import ApiError
from app.identity import service as identity
from app.identity.schemas import AttributeOut
from app.identity.sensitive import sensitive_category
from app.review.service import clean_text


def _not_found() -> ApiError:
    return ApiError("not_found", "Card not found.", 404)


def _claim_states(content: dict[str, Any], live: dict[str, AttributeOut]) -> dict[str, str]:
    states = {}
    for c in content["claims"]:
        a = live.get(c["attribute_id"])
        if a is None:
            states[c["attribute_id"]] = "removed"
        elif (a.label, a.value) != (c["label"], c["value"]):
            states[c["attribute_id"]] = "changed"
        else:
            states[c["attribute_id"]] = "current"
    return states


def _out(row: dict[str, Any], live: dict[str, AttributeOut]) -> CardOut:
    states = _claim_states(row["content"], live)
    return CardOut(
        id=row["id"], lens=row["lens"], version=row["version"], revision=row["current_revision"],
        visibility=row["visibility"], origin=row["origin"],
        identity_revision=row["identity_revision"], identity_hash=row["identity_hash"],
        snapshot_id=row["snapshot_id"], variant=row["variant"], content=row["content"],
        content_hash=row["content_hash"], provenance=row.get("provenance"),
        freshness="current" if all(s == "current" for s in states.values()) else "outdated",
        claim_states=states, created_at=row["created_at"], updated_at=row["updated_at"],
    )  # fmt: skip


def _live(state: identity.IdentityState) -> dict[str, AttributeOut]:
    return {str(a.id): a for a in state.attributes}


def write_revision(
    conn, uid, card_id, revision, origin, state_or_prev, content, provenance=None
) -> None:
    """state_or_prev is (identity_revision, identity_hash, snapshot_id)."""
    engine.validate_content(content)
    ir, ih, sid = state_or_prev
    repository.insert_revision(
        conn, uid, card_id, revision, origin, ir, ih, sid, content["variant"], content,
        engine.content_hash(content), provenance,
    )  # fmt: skip


# ---- reading -------------------------------------------------------------------------------


def list_cards(database: Database, user: AuthUser) -> CardList:
    with database.session(user) as conn:
        state = identity.identity_state(conn, user.user_id)
        rows = repository.list_cards(conn, user.user_id)
    live = _live(state)
    return CardList(
        identity_revision=state.revision, eligible_count=len(state.attributes),
        minimum=engine.MIN_ATTRIBUTES, limit=engine.MAX_CARDS,
        cards=[_out(r, live) for r in rows],
    )  # fmt: skip


def get_card(database: Database, user: AuthUser, card_id: uuid.UUID) -> CardOut:
    with database.session(user) as conn:
        state = identity.identity_state(conn, user.user_id)
        row = repository.get_card(conn, user.user_id, card_id)
    if row is None:
        raise _not_found()
    return _out(row, _live(state))


def list_revisions(database: Database, user: AuthUser, card_id: uuid.UUID) -> list[RevisionSummary]:
    with database.session(user) as conn:
        if repository.get_card(conn, user.user_id, card_id) is None:
            raise _not_found()
        rows = repository.revisions(conn, user.user_id, card_id)
    return [
        RevisionSummary(**{k: r[k] for k in RevisionSummary.model_fields if k != "title"},
                        title=r["content"]["title"])
        for r in rows
    ]  # fmt: skip


def get_revision(
    database: Database, user: AuthUser, card_id: uuid.UUID, revision: int
) -> RevisionOut:
    with database.session(user) as conn:
        if repository.get_card(conn, user.user_id, card_id) is None:
            raise _not_found()
        rows = repository.revisions(conn, user.user_id, card_id)
    for r in rows:
        if r["revision"] == revision:
            return RevisionOut(
                **{k: r[k] for k in RevisionSummary.model_fields if k != "title"},
                title=r["content"]["title"], content=r["content"],
            )  # fmt: skip
    raise ApiError("not_found", "Revision not found.", 404)


def provenance(database: Database, user: AuthUser, card_id: uuid.UUID) -> Provenance:
    """Evidence for each claim, read live from the identity. Owner-only."""
    card = get_card(database, user, card_id)
    claims = []
    for c in card.content["claims"]:
        attribute_id = uuid.UUID(c["attribute_id"])
        try:
            detail = identity.get_attribute(database, user, attribute_id)
        except ApiError:
            claims.append(ClaimProvenance(attribute_id=attribute_id, state="removed",
                                          support=None, sources=[]))  # fmt: skip
            continue
        removed = detail.attribute.status == "removed"
        claims.append(
            ClaimProvenance(
                attribute_id=attribute_id,
                state="removed" if removed else card.claim_states[c["attribute_id"]],
                support=detail.attribute.support,
                sources=[] if removed else detail.sources,
            )
        )
    return Provenance(claims=claims)


# ---- generation ----------------------------------------------------------------------------


def generate(database: Database, user: AuthUser, body: GenerateIn) -> tuple[GenerateOut, bool]:
    uid = user.user_id
    with database.session(user) as conn:
        state = identity.identity_state(conn, uid, lock=True)
        if body.expected_identity_revision != state.revision:
            raise ApiError(
                "stale_identity",
                "Your identity changed since you opened this. Nothing was made. Reload to see it.",
                409,
            )
        if len(state.attributes) < engine.MIN_ATTRIBUTES:
            raise ApiError(
                "insufficient_identity",
                "The mirror needs at least two things in your identity before it can make cards.",
                422,
            )
        owned_rows = repository.list_cards(conn, uid)
        owned = {r["concept_key"] for r in owned_rows}
        found = engine.concepts([a.model_dump() for a in state.attributes])
        fresh = [c for c in found if c.concept_key not in owned]
        room = engine.MAX_CARDS - len(owned_rows)
        if fresh and room <= 0:
            raise ApiError("card_limit", "You have as many cards as the studio can hold. "
                           "Delete one to make room.", 409)  # fmt: skip
        chosen = fresh[: min(engine.MAX_PER_GENERATION, room)]
        meta = (state.revision, state.content_hash, state.snapshot_id)
        for concept in chosen:
            card_id = repository.insert_card(conn, uid, concept.concept_key, concept.lens)
            write_revision(conn, uid, card_id, 1, "generated", meta, engine.propose(concept))
        rows = repository.list_cards(conn, uid)
    live = _live(state)
    made = {c.concept_key for c in chosen}
    return (
        GenerateOut(
            identity_revision=state.revision,
            created=[_out(r, live) for r in rows if r["concept_key"] in made],
            existing=len(found) - len(fresh),
            remaining=len(fresh) - len(chosen),
        ),
        bool(chosen),
    )


# ---- editing -------------------------------------------------------------------------------


def user_text(text: str, field: str, limit: int) -> str:
    cleaned = clean_text(text, field, limit)
    if sensitive_category(cleaned, ""):
        raise ApiError(
            "sensitive_category",
            "UNTOLD does not keep statements about health, sexuality, religion, politics, "
            "ethnicity, immigration status or precise location.",
            422,
        )
    return cleaned


def locked_card(conn, uid, card_id, expected_version) -> dict[str, Any]:
    row = repository.get_card(conn, uid, card_id, lock=True)
    if row is None:
        raise _not_found()
    if row["version"] != expected_version:
        raise ApiError(
            "stale_card",
            "This card changed somewhere else. Nothing was saved. Reload to see it.",
            409,
        )
    return row


def edit(database: Database, user: AuthUser, card_id: uuid.UUID, body: EditIn) -> CardOut:
    uid = user.user_id
    with database.session(user) as conn:
        state = identity.identity_state(conn, uid, lock=True)
        row = locked_card(conn, uid, card_id, body.expected_version)
        prev = row["content"]
        keep = {**prev, "art": dict(prev["art"])}
        if body.title is not None:
            keep["title"], keep["title_source"] = user_text(body.title, "Title", 60), "user"
        if body.description is not None:
            keep["description"] = user_text(body.description, "Description", 240)
            keep["description_source"] = "user"
        if body.art is not None:
            for field, value in body.art.model_dump(exclude_none=True).items():
                if value not in getattr(engine, field.upper() + "S"):
                    raise ApiError("invalid_card", f"Unknown {field}.", 422)
                keep["art"][field] = value
            keep["art"]["source"] = "user"
        claims = prev["claims"]
        if body.claim_ids is not None:
            wanted = {str(i) for i in body.claim_ids}
            if not wanted or not wanted <= {c["attribute_id"] for c in claims}:
                raise ApiError("invalid_card", "A card keeps 1 or more of its own claims.", 422)
            claims = [c for c in claims if c["attribute_id"] in wanted]
        unchanged_claims = len(claims) == len(prev["claims"])
        content = engine.compose(claims, prev["lens"], prev["variant"], row["concept_key"],
                                 keep=keep, keep_ai=unchanged_claims)  # fmt: skip
        if engine.content_hash(content) == row["content_hash"]:
            raise ApiError("no_change", "Nothing was changed.", 422)
        revision = row["current_revision"] + 1
        meta = (row["identity_revision"], row["identity_hash"], row["snapshot_id"])
        write_revision(conn, uid, card_id, revision, "edited", meta, content)
        if not repository.bump(conn, uid, card_id, body.expected_version):
            raise _not_found()
        saved = repository.get_card(conn, uid, card_id)
    assert saved is not None
    return _out(saved, _live(state))


# ---- regeneration --------------------------------------------------------------------------


def regenerate(
    database: Database, user: AuthUser, card_id: uuid.UUID, body: RegenerateIn
) -> RegenerateOut:
    uid = user.user_id
    with database.session(user) as conn:
        state = identity.identity_state(conn, uid, lock=True)
        if body.expected_identity_revision != state.revision:
            raise ApiError(
                "stale_identity",
                "Your identity changed since you opened this. Nothing was changed. Reload.",
                409,
            )
        row = locked_card(conn, uid, card_id, body.expected_version)
        prev = row["content"]
        live = _live(state)
        wanted = [c["attribute_id"] for c in prev["claims"]]
        kept = [live[i].model_dump() for i in wanted if i in live]
        dropped = [uuid.UUID(i) for i in wanted if i not in live]
        if not kept:
            raise ApiError(
                "claims_unavailable",
                "Everything this card was about has been removed from your identity.",
                422,
            )
        variant = body.variant if body.variant is not None else prev["variant"] + 1
        content = engine.compose(
            engine.order_claims(kept, variant), prev["lens"], variant, row["concept_key"],
            keep=None if body.replace_my_text else prev,
        )  # fmt: skip
        meta = (state.revision, state.content_hash, state.snapshot_id)
        digest = engine.content_hash(content)
        if digest == row["content_hash"] and state.content_hash == row["identity_hash"]:
            return RegenerateOut(status="unchanged", card=_out(row, live), dropped=dropped)
        write_revision(conn, uid, card_id, row["current_revision"] + 1, "regenerated", meta,
                        content)  # fmt: skip
        if not repository.bump(conn, uid, card_id, body.expected_version):
            raise _not_found()
        saved = repository.get_card(conn, uid, card_id)
    assert saved is not None
    replaced = not body.replace_my_text and "ai" in (
        prev["title_source"],
        prev["description_source"],
        prev["art"]["source"],
    )
    return RegenerateOut(status="created", card=_out(saved, live), dropped=dropped,
                         ai_text_replaced=replaced)  # fmt: skip


# ---- deletion ------------------------------------------------------------------------------


def delete(database: Database, user: AuthUser, card_id: uuid.UUID) -> DeleteOut:
    with database.session(user) as conn:
        if repository.get_card(conn, user.user_id, card_id, lock=True) is None:
            raise _not_found()
        return DeleteOut(
            deleted=True, revisions_deleted=repository.delete_card(conn, user.user_id, card_id)
        )
