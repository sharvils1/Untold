"""Property tests for the canonical identity (spec 05). Pure ones need no database; the stateful
one runs random user actions against real PostgreSQL (Supabase shim, not real Supabase)."""

import random
import sys
import uuid
from pathlib import Path

import pytest
from hypothesis import HealthCheck, event, given, settings
from hypothesis import strategies as st

from app.auth.verifier import AuthUser
from app.errors import ApiError
from app.identity import service, snapshot
from app.identity.rules import derive_status, support_state
from app.identity.schemas import AuthorIn, UpdateIn
from app.identity.serializer import public_view

CFG = settings(max_examples=200, deadline=None)
DB_CFG = settings(
    max_examples=60, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)

WORD = st.text(alphabet="abcdefghij ", min_size=1, max_size=12).map(str.strip).filter(bool)
VIS = st.sampled_from(["private", "connections", "public"])
STATUS = st.sampled_from(["confirmed", "edited", "removed"])
SUPPORT = st.sampled_from(["authored", "supported", "source_rejected", "source_deleted"])


@st.composite
def rows(draw):
    out = []
    for i in range(draw(st.integers(0, 10))):
        out.append(
            {
                "id": uuid.UUID(int=i + 1), "attr_key": f"k/{draw(WORD)}{i}",
                "category": draw(st.sampled_from(["interest", "goal", "custom"])),
                "label": draw(WORD), "value": draw(WORD),
                "basis": draw(st.sampled_from(["explicit", "mixed", "inferred", "user_stated"])),
                "confidence": draw(st.none() | st.floats(0, 1)),
                "visibility": draw(VIS), "origin": draw(st.sampled_from(["promoted", "authored"])),
                "status": draw(STATUS), "support": draw(SUPPORT), "evidence": "EVIDENCE",
            }
        )  # fmt: skip
    return out


@CFG
@given(rows(), st.randoms())
def test_snapshot_hash_is_independent_of_input_order(items, rnd: random.Random):
    shuffled = list(items)
    rnd.shuffle(shuffled)
    assert snapshot.content_hash(snapshot.build_content(items)) == snapshot.content_hash(
        snapshot.build_content(shuffled)
    )


@CFG
@given(rows())
def test_snapshot_never_holds_removed_rows_or_forbidden_keys(items):
    content = snapshot.build_content(items)
    assert len(content["attributes"]) == sum(1 for r in items if r["status"] != "removed")
    for e in content["attributes"]:
        assert set(e) == set(snapshot.ENTRY_KEYS)
    assert "EVIDENCE" not in snapshot.canonical_json(content)


@CFG
@given(rows())
def test_public_view_contains_only_public_active_supported_allowlisted_fields(items):
    out = public_view(items)
    by_id = {str(r["id"]): r for r in items}
    for e in out:
        assert set(e) == {"id", "category", "label", "value"}
        r = by_id[e["id"]]
        assert r["visibility"] == "public" and r["status"] != "removed"
        assert r["support"] in ("authored", "supported")
    expected = [r for r in items if r["visibility"] == "public" and r["status"] != "removed"
                and r["support"] in ("authored", "supported")]  # fmt: skip
    assert len(out) == len(expected)
    assert "EVIDENCE" not in repr(out)


@CFG
@given(WORD, WORD, WORD, WORD)
def test_status_is_confirmed_exactly_when_text_is_unchanged(a, b, c, d):
    assert (derive_status(a, b, c, d) == "confirmed") == ((a, b) == (c, d))


@CFG
@given(
    st.lists(
        st.none() | st.sampled_from(["proposed", "confirmed", "edited", "rejected"]), max_size=5
    )
)
def test_support_state_for_promoted_attributes(links):
    state = support_state("promoted", links)
    live = [s for s in links if s is not None and s != "rejected"]
    if live:
        assert state == "supported"
    elif any(s is not None for s in links):
        assert state == "source_rejected"
    else:
        assert state == "source_deleted"
    assert support_state("authored", links) == "authored"


# ---- stateful: random user actions on real PostgreSQL ----------------------------------------
def _seed_promoted(admin, uid, n):
    """A promoted attribute with a source link, written as the earlier layers would have left it."""
    sys.path.append(str(Path(__file__).resolve().parents[1] / "integration"))
    from test_extraction_migrations import discovery, request, submission

    eid = request(admin, uid)
    sid = submission(admin, uid, eid)
    did = discovery(admin, uid, sid, eid, attr=f"interest-p{n}")
    aid = admin.execute(
        "insert into public.identity_attributes (user_id, attr_key, origin, category, label, value,"
        " original_label, original_value, basis, confidence, promoted_run_id, promoted_group_key)"
        " values (%s, %s, 'promoted', 'interest', 'Seed', 'Seeded value', 'Seed', 'Seeded value',"
        " 'explicit', 0.6, gen_random_uuid(), 'interest/seed') returning id",
        [uid, f"interest/seed{n}"],
    ).fetchone()[0]
    admin.execute(
        "insert into public.identity_attribute_sources (user_id, attribute_id, discovery_id, role,"
        " position) values (%s, %s, %s, 'chosen', 0)",
        [uid, aid, did],
    )
    admin.execute(
        "insert into public.identity_profiles (user_id, revision) values (%s, 0)"
        " on conflict do nothing",
        [uid],
    )
    admin.execute(
        "update public.identity_profiles set revision = revision + 1 where user_id = %s", [uid]
    )
    rev = admin.execute("select revision from public.identity_profiles where user_id = %s",
                        [uid]).fetchone()[0]  # fmt: skip
    rid = admin.execute(
        "insert into public.identity_revisions (user_id, revision, action) values (%s, %s,"
        " 'promote') returning id",
        [uid, rev],
    ).fetchone()[0]
    admin.execute(
        "insert into public.identity_attribute_history (user_id, revision_id, attribute_id, action,"
        " after) values (%s, %s, %s, 'promote', '{}'::jsonb)",
        [uid, rid, aid],
    )
    return aid, did


OPS = st.lists(
    st.tuples(
        st.sampled_from(
            [
                "author",
                "edit",
                "public",
                "private",
                "remove",
                "restore",
                "snapshot",
                "reject_source",
                "unreject_source",
                "stale_edit",
            ]
        ),  # fmt: skip
        st.integers(0, 3),
        WORD,
    ),
    min_size=1,
    max_size=12,
)


def _check_invariants(admin, uid, seen_snapshots):
    q = lambda sql, *a: admin.execute(sql, [uid, *a]).fetchall()  # noqa: E731
    (revision,) = q("select revision from public.identity_profiles where user_id = %s")[0]
    nums = [
        r[0]
        for r in q("select revision from public.identity_revisions where user_id = %s order by 1")
    ]
    assert nums == list(range(1, revision + 1))
    for aid, status, label, value, ol, ov, vis, version, removed_at in q(
        "select id, status, label, value, original_label, original_value, visibility, version,"
        " removed_at from public.identity_attributes where user_id = %s"
    ):
        (n,) = admin.execute(
            "select count(*) from public.identity_attribute_history where attribute_id = %s", [aid]
        ).fetchone()
        assert version == n  # exactly one history row per version
        if status == "removed":
            assert vis == "private" and removed_at is not None
        else:
            assert status == derive_status(label, value, ol, ov) and removed_at is None
    for sid, ver, hsh, content in q(
        "select id, version, content_hash, content from public.identity_snapshots"
        " where user_id = %s order by version"
    ):
        assert snapshot.content_hash(content) == hsh
        assert seen_snapshots.setdefault(sid, (ver, hsh, repr(content))) == (
            ver,
            hsh,
            repr(content),
        )
    versions = [
        r[0]
        for r in q("select version from public.identity_snapshots where user_id = %s order by 1")
    ]
    assert versions == list(range(1, len(versions) + 1))


@DB_CFG
@given(OPS)
def test_any_sequence_of_user_actions_keeps_identity_invariants(shared_database, shared_db, ops):
    uid = next(iter(__import__("apiutil").PROPERTY_USERS))
    user = AuthUser(uid, None)
    with shared_database.session(user) as conn:
        conn.execute("select public.identity_erase()")
    shared_db.execute("delete from public.extraction_requests where user_id = %s", [uid])
    aid, did = _seed_promoted(shared_db, uid, 0)
    ids = [aid]
    seen: dict = {}
    try:
        for op, index, text in ops:
            target = ids[index % len(ids)]
            before = shared_db.execute(
                "select revision from public.identity_profiles where user_id = %s", [uid]
            ).fetchone()[0]
            try:
                if op == "author":
                    ids.append(service.author(shared_database, user,
                                              AuthorIn(category="custom", label=text, value=text)).id)  # fmt: skip
                elif op == "reject_source":
                    shared_db.execute(
                        "update public.discoveries set status='rejected' where id=%s", [did]
                    )
                elif op == "unreject_source":
                    shared_db.execute(
                        "update public.discoveries set status='confirmed' where id=%s", [did]
                    )
                elif op == "snapshot":
                    service.save_snapshot(shared_database, user, before)
                else:
                    cur = service.get_attribute(shared_database, user, target).attribute
                    if op in ("remove", "restore"):
                        (service.remove if op == "remove" else service.restore)(
                            shared_database, user, target, cur.version
                        )
                    else:
                        version = max(1, cur.version - 1) if op == "stale_edit" else cur.version
                        body = {
                            "edit": {"label": text}, "stale_edit": {"label": text},
                            "public": {"visibility": "public", "confirm_public": True},
                            "private": {"visibility": "private"},
                        }[op]  # fmt: skip
                        service.update(shared_database, user, target,
                                       UpdateIn(expected_version=version, **body))  # fmt: skip
                event(f"{op}:ok")
            except ApiError as e:
                event(f"{op}:{e.code}")
                assert e.status in (404, 409, 422), e.code
                after = shared_db.execute(
                    "select revision from public.identity_profiles where user_id = %s", [uid]
                ).fetchone()
                assert after is None or after[0] == before  # a refused action changes nothing
            _check_invariants(shared_db, uid, seen)
            # Whatever happened, the public preview is exactly the eligible rows.
            preview = {p.id for p in service.public_preview(shared_database, user).attributes}
            eligible = {
                a.id for a in service.get_identity(shared_database, user).attributes
                if a.visibility == "public" and a.support in ("authored", "supported")
            }  # fmt: skip
            assert preview == eligible
    finally:
        pass


pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")
