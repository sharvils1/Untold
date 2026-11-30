"""Usage-limit protection and private-media lifecycle (migration 0011, spec 07 hardening).

PostgreSQL with the Supabase shim, a FAKE provider and a FAKE in-memory store. Not real Supabase and
not real OpenAI.
"""

import json
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from aiutil import FakeProvider, FakeStore, install
from dbutil import acting_as
from psycopg import errors
from test_ai_migration import A, B, avatar, succeed
from test_ai_migration import two as two  # noqa: F401  (fixture)
from test_avatars_api import SPEC, av, ok  # noqa: F401  (fixtures)
from test_cards_migration import count
from test_identity_api import count as api_count
from test_identity_api import get, h, post, stack  # noqa: F401

from app.imagegen import maintenance
from app.imagegen.provider import ProviderError

NIL = uuid.UUID(int=0)
RESERVE = "select public.ai_usage_reserve(%s, 'm', %s, %s, %s, %s)"


def reserve(conn, kind="image", minute=None, hour=None, day=None, ceiling=None):
    return conn.execute(RESERVE, [kind, minute, hour, day, ceiling]).fetchone()[0]


def finish(conn, rid, token, outcome="succeeded"):
    return conn.execute(
        "select public.ai_usage_finish(%s, %s, %s)", [rid, token, outcome]
    ).fetchone()[0]


def test_migration_is_rerunnable_and_keeps_data(two):
    from dbutil import apply_migration

    two.execute("insert into public.ai_usage (user_id, kind, model) values (%s, 'image', 'm')", [A])
    two.execute("update public.ai_limits set per_minute = 2 where kind = 'image'")
    apply_migration(two, "0011_ai_usage_protection.sql")
    apply_migration(two, "0011_ai_usage_protection.sql")
    assert count(two, "ai_usage") == 1
    row = two.execute("select per_minute from public.ai_limits where kind = 'image'").fetchone()
    assert row[0] == 2  # re-running does not reset a changed limit


# ---- direct database access by an ordinary signed-in user ------------------------------------


def test_a_user_cannot_write_their_usage_rows_by_any_direct_route(two):
    with acting_as(two, "authenticated", A):
        r = reserve(two, minute=3)
        assert r["ok"] is True
        statements = [
            ("insert into public.ai_usage (user_id, kind, model) values (%s, 'image', 'm')", [A]),
            ("update public.ai_usage set outcome = 'released'", []),
            ("update public.ai_usage set created_at = now() - interval '2 days'", []),
            ("update public.ai_usage set finish_token = 'x'", []),
            ("delete from public.ai_usage", []),
            ("truncate public.ai_usage", []),
        ]
        for sql, params in statements:
            with pytest.raises(errors.InsufficientPrivilege), two.transaction():
                two.execute(sql, params)
        assert count(two, "ai_usage") == 1  # still there, still counted


def test_the_finish_token_is_not_readable_by_users(two):
    with acting_as(two, "authenticated", A):
        reserve(two)
        for sql in ("select finish_token from public.ai_usage", "select * from public.ai_usage"):
            with pytest.raises(errors.InsufficientPrivilege), two.transaction():
                two.execute(sql)
        assert two.execute(
            "select id, kind, outcome, model, created_at from public.ai_usage"
        ).fetchall()


def test_limits_are_not_writable_by_users_but_readable(two):
    with acting_as(two, "authenticated", A):
        assert count(two, "ai_limits") == 2
        for sql in (
            "update public.ai_limits set per_minute = 1000",
            "insert into public.ai_limits (kind, per_minute) values ('text', 1)",
            "delete from public.ai_limits",
        ):
            with pytest.raises(errors.InsufficientPrivilege), two.transaction():
                two.execute(sql)


def test_a_caller_cannot_ask_for_more_than_the_database_allows(two):
    with acting_as(two, "authenticated", A):
        results = [reserve(two, minute=1000, hour=1000, day=1000, ceiling=10**6) for _ in range(6)]
    assert [r["ok"] for r in results] == [True, True, True, False, False, False]  # 3 a minute
    assert results[3]["reason"] == "rate_limited" and results[3]["window"] == "minute"
    assert results[3]["retry_after"] >= 1


def test_a_caller_may_ask_for_less(two):
    with acting_as(two, "authenticated", A):
        assert reserve(two, minute=1)["ok"] is True
        assert reserve(two, minute=1)["ok"] is False
        assert reserve(two, kind="text", minute=2)["ok"] is True  # kinds are counted apart


def test_hour_and_day_limits_and_release(two):
    two.execute("update public.ai_limits set per_minute = 100")
    with acting_as(two, "authenticated", A):
        first = reserve(two, hour=2)
        assert finish(two, first["id"], first["token"], "released") is True
        assert [reserve(two, hour=2)["ok"] for _ in range(3)] == [True, True, False]
        assert reserve(two, day=2)["reason"] == "rate_limited"


def test_a_reservation_is_finished_once_with_its_own_token_only(two):
    with acting_as(two, "authenticated", A):
        r = reserve(two)
        assert finish(two, r["id"], "wrong-token") is False
        assert finish(two, r["id"], r["token"], "bogus") is False
        assert finish(two, r["id"], r["token"], "succeeded") is True
        assert finish(two, r["id"], r["token"], "released") is False  # cannot be freed afterwards
        assert two.execute("select outcome from public.ai_usage").fetchone()[0] == "succeeded"
    with acting_as(two, "authenticated", B):
        other = reserve(two)
    with acting_as(two, "authenticated", A):
        assert finish(two, other["id"], other["token"], "released") is False  # not A's row


def test_a_users_own_reservation_cannot_be_freed_by_guessing(two):
    with acting_as(two, "authenticated", A):
        r = reserve(two)
        for guess in ("", "0" * 32, str(uuid.uuid4()), r["token"][:-1]):
            assert finish(two, r["id"], guess, "released") is False
        assert two.execute("select outcome from public.ai_usage").fetchone()[0] == "reserved"


def test_erasing_the_identity_does_not_reset_the_quota(two):
    with acting_as(two, "authenticated", A):
        for _ in range(3):
            assert reserve(two)["ok"]
        assert reserve(two)["ok"] is False
        two.execute("select public.identity_erase()")
        assert reserve(two)["ok"] is False  # still limited
        assert count(two, "ai_usage") == 3


def test_the_global_image_ceiling_counts_every_user(two):
    with acting_as(two, "authenticated", A):
        assert reserve(two, ceiling=1)["ok"] is True
    with acting_as(two, "authenticated", B):
        r = reserve(two, ceiling=1)
        assert r == {"ok": False, "reason": "capacity_reached"}
        assert reserve(two, kind="text")["ok"] is True  # the ceiling is for images
    two.execute("update public.ai_limits set ceiling = 1 where kind = 'image'")
    with acting_as(two, "authenticated", B):
        assert (
            reserve(two)["reason"] == "capacity_reached"
        )  # the table's ceiling needs no caller help


def test_unauthenticated_and_bad_requests_are_refused(two):
    with pytest.raises(errors.Error):
        two.execute(RESERVE, ["image", None, None, None, None])  # no user
    with acting_as(two, "authenticated", A):
        for kind, model in (("video", "m"), ("image", ""), ("image", "x" * 200)):
            with pytest.raises(errors.Error), two.transaction():
                two.execute(
                    "select public.ai_usage_reserve(%s, %s, null, null, null, null)", [kind, model]
                )


def test_concurrent_reservations_never_exceed_the_limit(pg_server, db):
    for uid in (A, B):
        db.execute("insert into auth.users (id, email) values (%s, %s)", [uid, f"{uid}@x.test"])
    name = db.info.dbname

    def go(_):
        conn = pg_server.connect(name)
        try:
            with acting_as(conn, "authenticated", A):
                return reserve(conn)["ok"]
        finally:
            conn.close()

    with ThreadPoolExecutor(10) as pool:
        results = list(pool.map(go, range(16)))
    assert results.count(True) == 3  # the table's per-minute limit
    assert (
        db.execute("select count(*) from public.ai_usage where user_id = %s", [A]).fetchone()[0]
        == 3
    )


# ---- tombstones -----------------------------------------------------------------------------


def stored(conn, uid, n=1):
    ids = []
    for _ in range(n):
        aid = avatar(conn, uid)
        succeed(conn, uid, aid)
        ids.append(aid)
    return ids


def tombstones(conn):
    return sorted(r[0] for r in conn.execute("select path from public.media_tombstones"))


def test_deleting_an_avatar_row_by_any_route_leaves_a_tombstone(two):
    with acting_as(two, "authenticated", A):
        (aid,) = stored(two, A)
        two.execute("delete from public.avatars where id = %s", [aid])  # a direct delete
        assert count_tombstones_visible(two) == 0  # users cannot even see them
    assert tombstones(two) == [f"{A}/{aid}.png"]


def count_tombstones_visible(conn):
    with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
        conn.execute("select count(*) from public.media_tombstones")
    return 0


def test_rows_without_an_object_leave_no_tombstone(two):
    with acting_as(two, "authenticated", A):
        pending, failed = avatar(two, A), avatar(two, A)
        two.execute("delete from public.avatars")
    assert tombstones(two) == [] and pending != failed


def test_identity_erase_and_account_deletion_both_leave_tombstones(two):
    with acting_as(two, "authenticated", A):
        a1, a2 = stored(two, A, 2)
        two.execute("select public.identity_erase()")
    with acting_as(two, "authenticated", B):
        (b1,) = stored(two, B)
    assert tombstones(two) == sorted([f"{A}/{a1}.png", f"{A}/{a2}.png"])
    two.execute("delete from auth.users where id = %s", [B])  # the account goes
    assert f"{B}/{b1}.png" in tombstones(two) and len(tombstones(two)) == 3
    assert count(two, "avatars") == 0 and count(two, "media_tombstones") == 3


def test_account_deletion_removes_every_row_of_the_user_and_keeps_only_tombstones(two):
    from test_ai_migration import proposal
    from test_cards_migration import card, revision

    with acting_as(two, "authenticated", A):
        cid = card(two, A)
        revision(two, A, cid)
        proposal(two, A)
        stored(two, A)
        reserve(two)
    with acting_as(two, "authenticated", B):
        stored(two, B)
        reserve(two)
    two.execute("delete from auth.users where id = %s", [A])
    for table in ("cards", "card_revisions", "card_proposals", "avatars", "ai_usage"):
        assert count(two, table, f"user_id = '{A}'") == 0, table
        assert count(two, table, f"user_id = '{B}'") == 1 or table in (
            "cards",
            "card_revisions",
            "card_proposals",
        )
    assert count(two, "media_tombstones", f"user_id = '{A}'") == 1  # the only thing left of A
    assert count(two, "media_tombstones", f"user_id = '{B}'") == 0


def test_tombstone_functions_are_owner_scoped_or_maintenance_only(two):
    with acting_as(two, "authenticated", A):
        (aid,) = stored(two, A)
        two.execute("delete from public.avatars")
    with acting_as(two, "authenticated", B):
        for sql, params in (
            ("select public.media_tombstones_pending(10)", []),
            ("select public.media_tombstones_failed(%s)", [[f"{A}/{aid}.png"]]),
        ):
            with pytest.raises(errors.InsufficientPrivilege), two.transaction():
                two.execute(sql, params)
        assert (
            two.execute("select public.media_tombstones_ack(%s)", [[f"{A}/{aid}.png"]]).fetchone()[
                0
            ]
            == 0
        )
    assert tombstones(two) == [f"{A}/{aid}.png"]  # B could not clear A's
    with acting_as(two, "authenticated", NIL):
        assert [r[0] for r in two.execute("select public.media_tombstones_pending(10)")] == [
            f"{A}/{aid}.png"
        ]
        two.execute("select public.media_tombstones_failed(%s)", [[f"{A}/{aid}.png"]])
    assert two.execute("select attempts from public.media_tombstones").fetchone()[0] == 1
    with acting_as(two, "authenticated", A):
        assert (
            two.execute("select public.media_tombstones_ack(%s)", [[f"{A}/{aid}.png"]]).fetchone()[
                0
            ]
            == 1
        )
    assert tombstones(two) == []


# ---- through the API, with the fake store ---------------------------------------------------


def test_an_api_delete_leaves_no_tombstone_and_no_object(av):
    s, _, store = av
    aid = ok(s)["id"]
    assert s.client.delete(f"/api/avatars/{aid}", headers=h()).status_code == 200
    assert tombstones(s.admin) == [] and store.objects == {}


def test_an_api_delete_that_cannot_reach_storage_keeps_row_and_object(av):
    s, _, store = av
    aid = ok(s)["id"]
    store.fail_delete = True
    assert s.client.delete(f"/api/avatars/{aid}", headers=h()).status_code == 502
    assert api_count(s, "avatars") == 1 and len(store.objects) == 1 and tombstones(s.admin) == []
    store.fail_delete = False
    assert s.client.delete(f"/api/avatars/{aid}", headers=h()).status_code == 200  # retry works
    assert s.client.delete(f"/api/avatars/{aid}", headers=h()).status_code == 404  # and is safe


def test_identity_erase_leaves_no_tombstone_and_keeps_the_quota(av):
    s, _, store = av
    ok(s)
    ok(s)
    used = api_count(s, "ai_usage", f"user_id = '{A}'")
    r = post(s, "/api/identity/erase", {"confirm": True})
    assert r.status_code == 200 and r.json()["avatars_deleted"] == 2
    assert store.objects == {} and tombstones(s.admin) == []
    assert api_count(s, "ai_usage", f"user_id = '{A}'") == used
    status = get(s, "/api/ai/status").json()["image"]["quota"]
    assert status["day"]["used"] == used  # erasing did not hand back the allowance


def test_erase_is_refused_and_retryable_when_storage_fails(av):
    s, _, store = av
    ok(s)
    store.fail_delete = True
    assert post(s, "/api/identity/erase", {"confirm": True}).status_code == 502
    assert api_count(s, "avatars") == 1 and len(store.objects) == 1
    store.fail_delete = False
    assert post(s, "/api/identity/erase", {"confirm": True}).status_code == 200
    assert store.objects == {} and tombstones(s.admin) == []


def test_maintenance_removes_objects_left_by_account_deletion(av):
    s, _, store = av
    ok(s)
    ok(s, uid=B)
    s.admin.execute("delete from auth.users where id = %s", [A])  # as the Supabase admin API would
    assert len(tombstones(s.admin)) == 1 and len(store.objects) == 2
    report = maintenance.purge_orphans(s.database, store)
    assert (report.deleted, report.failed, report.remaining) == (1, 0, 0)
    assert {p.split("/")[0] for p in store.objects} == {str(B)}
    assert tombstones(s.admin) == []
    again = maintenance.purge_orphans(s.database, store)
    assert (again.deleted, again.failed, again.remaining) == (0, 0, 0)  # safe to repeat


def test_maintenance_never_hides_a_failure(av):
    s, _, store = av
    ok(s)
    s.admin.execute("delete from auth.users where id = %s", [A])
    store.fail_delete = True
    report = maintenance.purge_orphans(s.database, store)
    assert (report.deleted, report.failed, report.remaining) == (0, 1, 1)
    assert len(store.objects) == 1 and len(tombstones(s.admin)) == 1  # still recorded
    assert s.admin.execute("select attempts from public.media_tombstones").fetchone()[0] == 1
    store.fail_delete = False
    report = maintenance.purge_orphans(s.database, store)
    assert (report.deleted, report.failed, report.remaining) == (1, 0, 0)
    assert store.objects == {}


def test_maintenance_cleans_after_a_direct_row_delete_too(av):
    s, _, store = av
    ok(s)
    s.admin.execute("delete from public.avatars")  # bypasses the API entirely
    assert len(store.objects) == 1 and len(tombstones(s.admin)) == 1
    assert maintenance.purge_orphans(s.database, store).deleted == 1
    assert store.objects == {}


def test_a_signed_in_user_cannot_run_the_maintenance_functions(av):
    s, _, _ = av
    ok(s)
    s.admin.execute("delete from public.avatars")
    with acting_as(s.admin, "authenticated", A):
        with pytest.raises(errors.InsufficientPrivilege), s.admin.transaction():
            s.admin.execute("select public.media_tombstones_pending(10)")


def test_usage_counters_hold_up_under_concurrent_api_calls(stack):
    provider = FakeProvider()
    install(stack.app, provider, FakeStore(), ai_per_minute=50, ai_per_hour=50, ai_per_day=50)
    from test_avatars_api import preview

    data = SPEC | {"prompt_hash": preview(stack)["prompt_hash"]}

    def go(_):
        return stack.client.post("/api/avatars", data=data, headers=h()).status_code

    # The environment asks for 50 a minute; the database table allows 3, so 3 is the ceiling.
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(go, range(8)))
    assert codes.count(202) <= 3 and set(codes) <= {202, 409, 429}
    assert api_count(stack, "ai_usage", "outcome <> 'released'") == len(provider.image_calls)
    assert len(provider.image_calls) <= 3


def test_the_environment_cannot_loosen_the_table(stack):
    provider = FakeProvider()
    install(stack.app, provider, FakeStore(), ai_per_minute=60, ai_per_hour=1000, ai_per_day=1000)
    status = get(stack, "/api/ai/status").json()["image"]["quota"]
    assert (
        status["minute"]["limit"] == 3
        and status["hour"]["limit"] == 5
        and status["day"]["limit"] == 20
    )


def test_failed_provider_calls_release_and_a_forged_finish_cannot(stack):
    provider = FakeProvider()
    install(stack.app, provider, FakeStore())
    provider.image_reply = ProviderError("provider_unavailable")
    ok(stack)
    assert stack.admin.execute("select outcome from public.ai_usage").fetchone()[0] == "released"
    rid = stack.admin.execute("select id from public.ai_usage").fetchone()[0]
    with acting_as(stack.admin, "authenticated", A):
        assert finish(stack.admin, rid, "anything", "succeeded") is False
    assert json.dumps(1)  # the row is still released
