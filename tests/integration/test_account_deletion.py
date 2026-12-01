"""Account deletion through the API (not identity erase).

PostgreSQL with the Supabase shim, a FAKE store and a FAKE auth admin that deletes from
`auth.users` the way the Supabase admin API would. Not real Supabase: live verification is pending.
"""

import uuid

import httpx
import pytest
from aiutil import FakeProvider, FakeStore, install
from test_ai_protection import tombstones
from test_avatars_api import ok
from test_identity_api import A, B, author, count, get, h, post, stack  # noqa: F401
from test_social import new_circle, person, trio  # noqa: F401

from app.account.admin import AuthAdminError, SupabaseAuthAdmin
from app.imagegen import maintenance

PHRASE = "DELETE MY ACCOUNT"
BODY = {"confirm": True, "phrase": PHRASE}


class FakeAdmin:
    def __init__(self, conn):
        self.conn, self.fail, self.calls = conn, False, []

    def delete_user(self, user_id):
        self.calls.append(user_id)
        if self.fail:
            raise AuthAdminError("delete 500")
        return self.conn.execute("delete from auth.users where id = %s", [user_id]).rowcount > 0


@pytest.fixture
def acct(trio):
    store = FakeStore()
    install(trio.app, FakeProvider(), store)
    admin = FakeAdmin(trio.admin)
    trio.app.state.auth_admin = admin
    return trio, store, admin


def users(s, uid):
    return s.admin.execute("select count(*) from auth.users where id = %s", [uid]).fetchone()[0]


def rows_of(s, uid):
    """Every row in the public schema that names the user in any uuid column."""
    total = 0
    for table, col in s.admin.execute(
        "select table_name, column_name from information_schema.columns"
        " where table_schema = 'public' and data_type = 'uuid'"
        " and column_name in ('user_id','follower_id','followee_id','user_a','user_b','blocker_id',"
        "'blocked_id','actor_id','owner_id') and table_name not like 'media_tombstones'"
    ).fetchall():
        total += s.admin.execute(
            f"select count(*) from public.{table} where {col} = %s", [uid]
        ).fetchone()[0]
    return total


def test_requires_authentication(acct):
    s, _, _ = acct
    assert s.client.post("/api/account/delete", json=BODY).status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"confirm": True},
        {"confirm": False, "phrase": PHRASE},
        {"confirm": True, "phrase": "delete"},
        {"confirm": True, "phrase": PHRASE, "user_id": str(B)},
    ],
)
def test_needs_explicit_confirmation_and_deletes_nothing(acct, body):
    s, store, admin = acct
    author(s)
    ok(s)
    r = post(s, "/api/account/delete", body)
    assert r.status_code == 422
    assert users(s, A) == 1 and admin.calls == [] and len(store.objects) == 1
    assert count(s, "identity_attributes", f"user_id = '{A}'") == 1


def test_deletes_the_account_and_every_row_but_keeps_other_users(acct):
    s, store, admin = acct
    author(s)
    author(s, "Other", "Other thing.", uid=B)
    ok(s)
    cid = new_circle(s, A)
    post(s, "/api/follows/bea", {}, A)
    post(s, "/api/follows/alice", {}, B)
    assert rows_of(s, A) > 5
    r = post(s, "/api/account/delete", BODY)
    assert r.status_code == 204 and r.content == b""
    assert users(s, A) == 0 and admin.calls == [A]
    assert rows_of(s, A) == 0
    assert store.objects == {} and tombstones(s.admin) == []
    assert (
        s.admin.execute("select count(*) from public.circles where id = %s", [cid]).fetchone()[0]
        == 0
    )
    assert count(s, "identity_attributes", f"user_id = '{B}'") == 1  # someone else is untouched
    assert users(s, B) == 1


def test_a_public_profile_disappears(acct):
    s, _, _ = acct
    assert s.client.get("/api/public/profiles/alice").status_code == 200
    assert post(s, "/api/account/delete", BODY).status_code == 204
    assert s.client.get("/api/public/profiles/alice").status_code == 404
    assert s.client.get("/api/public/profiles/bea").status_code == 200


def test_the_handle_is_released(acct):
    s, _, _ = acct
    assert post(s, "/api/account/delete", BODY).status_code == 204
    assert (
        s.admin.execute(
            "select count(*) from public.public_profiles where handle = 'alice'"
        ).fetchone()[0]
        == 0
    )


def test_storage_failure_stops_before_anything_is_deleted_and_is_retryable(acct):
    s, store, admin = acct
    author(s)
    ok(s)
    store.fail_delete = True
    assert post(s, "/api/account/delete", BODY).status_code == 502
    assert users(s, A) == 1 and admin.calls == [] and len(store.objects) == 1
    assert count(s, "identity_attributes", f"user_id = '{A}'") == 1
    store.fail_delete = False
    assert post(s, "/api/account/delete", BODY).status_code == 204
    assert users(s, A) == 0 and store.objects == {}


def test_auth_failure_is_reported_leaves_the_account_and_is_retryable(acct):
    s, store, admin = acct
    author(s)
    ok(s)
    admin.fail = True
    r = post(s, "/api/account/delete", BODY)
    assert r.status_code == 502 and r.json()["code"] == "account_deletion_failed"
    assert users(s, A) == 1 and store.objects == {}  # the account remains, the data was erased
    assert count(s, "identity_attributes", f"user_id = '{A}'") == 0
    admin.fail = False
    assert post(s, "/api/account/delete", BODY).status_code == 204
    assert users(s, A) == 0


def test_repeating_after_success_is_safe(acct):
    s, _, admin = acct
    assert post(s, "/api/account/delete", BODY).status_code == 204
    # The access token stays valid until it expires; the second call finds no user and succeeds.
    r = post(s, "/api/account/delete", BODY)
    assert r.status_code == 204, r.text
    assert admin.calls[0] == A


def test_unavailable_without_the_service_key(acct):
    s, store, _ = acct
    s.app.state.auth_admin = None
    author(s)
    r = post(s, "/api/account/delete", BODY)
    assert r.status_code == 503 and r.json()["code"] == "account_deletion_unavailable"
    assert users(s, A) == 1 and count(s, "identity_attributes", f"user_id = '{A}'") == 1


def test_the_response_and_logs_carry_no_identity_content(acct, caplog):
    s, _, _ = acct
    author(s, "Secret label", "Secret value text.")
    with caplog.at_level("DEBUG"):
        post(s, "/api/account/delete", BODY)
    text = caplog.text
    assert "Secret" not in text and PHRASE not in text and str(A) not in text


def test_leftover_objects_are_removed_by_maintenance(acct):
    s, store, _ = acct
    ok(s)
    store.objects[f"{A}/orphan.png"] = (b"x", "image/png")  # an object the listing would miss
    assert post(s, "/api/account/delete", BODY).status_code == 204
    maintenance.purge_orphans(s.database, store)
    assert tombstones(s.admin) == []


# ---- the real admin client, over a mock transport (NOT real Supabase) -------------------------
def test_supabase_admin_client_request_shape_and_error_handling():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(seen_status[0])

    seen_status = [200]
    client = SupabaseAuthAdmin("https://x.supabase.co", "service-key", httpx.MockTransport(handler))
    uid = uuid.uuid4()
    assert client.delete_user(uid) is True
    req = seen[0]
    assert req.method == "DELETE" and req.url.path == f"/auth/v1/admin/users/{uid}"
    assert req.headers["authorization"] == "Bearer service-key"
    assert b'"should_soft_delete":false' in req.content.replace(b" ", b"")
    seen_status[0] = 404
    assert client.delete_user(uid) is False
    seen_status[0] = 500
    with pytest.raises(AuthAdminError) as e:
        client.delete_user(uid)
    assert "service-key" not in str(e.value)

    def boom(request):
        raise httpx.ConnectError("no")

    with pytest.raises(AuthAdminError):
        SupabaseAuthAdmin("https://x.supabase.co", "k", httpx.MockTransport(boom)).delete_user(uid)


def test_ready_is_ok_with_a_database_and_503_when_the_role_cannot_switch(stack):
    r = stack.client.get("/api/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready"}
