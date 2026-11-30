"""Supabase Storage client against a FAKE HTTP transport (spec 07). Not real Supabase."""

import json

import httpx
import pytest

from app.imagegen.storage import BUCKET, StorageError, SupabaseImageStore

KEY = "service-role-" + "q7" * 16


def store(handler):
    return SupabaseImageStore("https://proj.supabase.co", KEY, httpx.MockTransport(handler))


def test_put_posts_bytes_to_the_private_bucket_with_the_service_key():
    seen = {}

    def handler(request):
        seen.update(url=str(request.url), method=request.method, body=request.content,
                    auth=request.headers["authorization"], ctype=request.headers["content-type"],
                    upsert=request.headers["x-upsert"])  # fmt: skip
        return httpx.Response(200, json={"Key": "x"})

    store(handler).put("u1/a.png", b"PNGDATA", "image/png")
    assert seen["url"] == f"https://proj.supabase.co/storage/v1/object/{BUCKET}/u1/a.png"
    assert seen["method"] == "POST" and seen["body"] == b"PNGDATA" and seen["ctype"] == "image/png"
    assert seen["auth"] == f"Bearer {KEY}" and seen["upsert"] == "false"
    assert "public" not in seen["url"] and "sign" not in seen["url"]


def test_get_uses_the_authenticated_route_never_a_public_one():
    seen = []

    def handler(request):
        seen.append(request.url.path)
        return httpx.Response(200, content=b"bytes")

    assert store(handler).get("u1/a.png") == b"bytes"
    assert seen == [f"/storage/v1/object/authenticated/{BUCKET}/u1/a.png"]


def test_delete_ignores_a_missing_object_but_not_other_failures():
    assert store(lambda r: httpx.Response(404)).delete("u1/a.png") is None
    with pytest.raises(StorageError):
        store(lambda r: httpx.Response(500)).delete("u1/a.png")


def test_delete_prefix_lists_then_deletes_in_one_call():
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path, json.loads(request.content or b"{}")))
        if request.url.path.endswith(f"/list/{BUCKET}"):
            return httpx.Response(200, json=[{"name": "a.png"}, {"name": "b.png"}])
        return httpx.Response(200, json=[])

    assert store(handler).delete_prefix("u1") == ["u1/a.png", "u1/b.png"]
    assert calls[0][2]["prefix"] == "u1/"
    assert calls[1][0] == "DELETE" and calls[1][2] == {"prefixes": ["u1/a.png", "u1/b.png"]}


def test_delete_prefix_with_nothing_makes_no_delete_call():
    calls = []

    def handler(request):
        calls.append(request.method)
        return httpx.Response(200, json=[])

    assert store(handler).delete_prefix("u1") == [] and calls == ["POST"]


@pytest.mark.parametrize("status", [400, 401, 403, 500])
def test_failures_raise_without_provider_text_or_key(status):
    def handler(request):
        return httpx.Response(status, json={"message": f"leak {KEY}"})

    with pytest.raises(StorageError) as e:
        store(handler).put("u1/a.png", b"x", "image/png")
    assert KEY not in str(e.value) and KEY not in repr(e.value)
    with pytest.raises(StorageError):
        store(handler).get("u1/a.png")
    with pytest.raises(StorageError):
        store(handler).delete_prefix("u1")


def test_unreachable_storage_is_a_storage_error():
    def handler(request):
        raise httpx.ConnectError("down")

    with pytest.raises(StorageError):
        store(handler).put("u1/a.png", b"x", "image/png")
