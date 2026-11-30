import httpx
import pytest
from authutil import (
    Clock,
    FakeFetch,
    ec_key,
    jwks_document,
    make_claims,
    make_verifier,
    rsa_key,
    sign,
)

from app.auth.errors import AuthError, AuthUnavailable
from app.auth.jwks import JwksProvider, http_fetch

A, B = ec_key("key-a"), ec_key("key-b")
URL = "https://proj.supabase.co/auth/v1/.well-known/jwks.json"


def provider(payload, **kw):
    fetch = payload if isinstance(payload, FakeFetch) else FakeFetch(payload)
    clock = kw.pop("clock", Clock())
    return JwksProvider(URL, fetch=fetch, clock=clock, **kw), fetch, clock


# ---- caching --------------------------------------------------------------------------------
def test_known_key_is_cached_within_ttl():
    p, fetch, clock = provider(jwks_document(A), ttl=600)
    p.get_key("key-a")
    clock.t += 599
    p.get_key("key-a")
    assert fetch.calls == 1


def test_cache_refreshes_after_ttl():
    p, fetch, clock = provider(jwks_document(A), ttl=600)
    p.get_key("key-a")
    clock.t += 601
    p.get_key("key-a")
    assert fetch.calls == 2


# ---- rotation and unknown key ids -----------------------------------------------------------
def test_rotation_new_kid_is_picked_up_after_the_refetch_interval():
    p, fetch, clock = provider(jwks_document(A), min_refetch=30)
    p.get_key("key-a")
    fetch.payload = jwks_document(A, B)
    clock.t += 31
    assert p.get_key("key-b") is not None
    assert fetch.calls == 2


def test_unknown_kid_does_not_refetch_inside_the_interval():
    p, fetch, clock = provider(jwks_document(A), min_refetch=30)
    p.get_key("key-a")
    fetch.payload = jwks_document(A, B)
    clock.t += 5
    with pytest.raises(AuthError) as e:
        p.get_key("key-b")
    assert e.value.reason == "unknown_kid" and fetch.calls == 1


def test_unknown_kid_after_refetch_is_rejected():
    p, fetch, clock = provider(jwks_document(A), min_refetch=30)
    p.get_key("key-a")
    clock.t += 31
    with pytest.raises(AuthError) as e:
        p.get_key("nope")
    assert e.value.reason == "unknown_kid" and fetch.calls == 2


def test_revoked_key_is_dropped_after_refresh():
    p, fetch, clock = provider(jwks_document(A, B), ttl=600, min_refetch=30)
    p.get_key("key-a")
    fetch.payload = jwks_document(B)
    clock.t += 601
    with pytest.raises(AuthError):
        p.get_key("key-a")


def test_rotation_end_to_end_with_verifier():
    v, fetch, clock = make_verifier(A, min_refetch=30)
    v.verify(sign(make_claims(), A))
    token_b = sign(make_claims(), B)
    with pytest.raises(AuthError) as e:
        v.verify(token_b)
    assert e.value.reason == "unknown_kid"
    fetch.payload = jwks_document(A, B)
    clock.t += 31
    assert v.verify(token_b).email == "user@example.com"


# ---- failures fail closed -------------------------------------------------------------------
@pytest.mark.parametrize(
    "payload",
    [
        RuntimeError("boom"),
        b"",
        b"not json",
        b"[]",
        b'{"keys": "nope"}',
        b'{"keys": []}',
        b'{"nokeys": 1}',
        b'{"keys": [{"kid": "x", "kty": "oct", "k": "c2VjcmV0"}]}',
        b'{"keys": [{"kid": "x", "kty": "EC", "crv": "P-256"}]}',
        b'{"keys": ["a", 1, null]}',
    ],
)
def test_bad_jwks_fails_closed(payload):
    p, _, _ = provider(payload)
    with pytest.raises(AuthUnavailable):
        p.get_key("key-a")


def test_symmetric_keys_in_jwks_are_never_used():
    doc = b'{"keys": [{"kid": "key-a", "kty": "oct", "k": "c2VjcmV0", "alg": "HS256"}]}'
    p, _, _ = provider(doc)
    with pytest.raises(AuthUnavailable):
        p.get_key("key-a")


def test_one_bad_entry_does_not_poison_the_good_ones():
    good = A.jwk
    bad = {"kid": "broken", "kty": "EC", "crv": "P-256", "x": "AA", "y": "AA"}
    p, _, _ = provider(jwks_document(extra=[bad, good]))
    assert p.get_key("key-a") is not None


def test_encryption_keys_are_ignored():
    enc = {**B.jwk, "use": "enc"}
    p, _, _ = provider(jwks_document(A, extra=[enc]))
    p.get_key("key-a")
    with pytest.raises(AuthError):
        p.get_key("key-b")


def test_fetch_failure_does_not_discard_fresh_cached_keys():
    p, fetch, clock = provider(jwks_document(A), ttl=600, min_refetch=30)
    p.get_key("key-a")
    fetch.payload = RuntimeError("down")
    clock.t += 40
    assert p.get_key("key-a") is not None  # still within ttl, served from cache
    with pytest.raises(AuthUnavailable):  # unknown kid while JWKS is down: cannot verify
        p.get_key("key-b")


def test_expired_cache_and_failing_fetch_fails_closed():
    p, fetch, clock = provider(jwks_document(A), ttl=600, min_refetch=30)
    p.get_key("key-a")
    fetch.payload = RuntimeError("down")
    clock.t += 601
    with pytest.raises(AuthUnavailable):
        p.get_key("key-a")


def test_failed_fetches_are_rate_limited_and_recover():
    p, fetch, clock = provider(RuntimeError("down"), min_refetch=30)
    for _ in range(5):
        with pytest.raises(AuthUnavailable):
            p.get_key("key-a")
    assert fetch.calls == 1
    fetch.payload = jwks_document(A)
    clock.t += 31
    assert p.get_key("key-a") is not None


def test_empty_refresh_does_not_replace_a_good_cache():
    p, fetch, clock = provider(jwks_document(A), ttl=600, min_refetch=30)
    p.get_key("key-a")
    fetch.payload = b'{"keys": []}'
    clock.t += 31
    with pytest.raises(AuthUnavailable):
        p.get_key("key-zzz")
    assert p.get_key("key-a") is not None


def test_error_messages_contain_no_url_or_key_material():
    p, _, _ = provider(RuntimeError("secret detail https://x"))
    with pytest.raises(AuthUnavailable) as e:
        p.get_key("k")
    assert "secret" not in str(e.value) and "https" not in str(e.value)
    assert e.value.__cause__ is None


# ---- http_fetch -----------------------------------------------------------------------------
def transport(handler):
    return httpx.MockTransport(handler)


def test_http_fetch_returns_body():
    t = transport(lambda r: httpx.Response(200, content=b'{"keys":[]}'))
    assert http_fetch(URL, transport=t) == b'{"keys":[]}'


@pytest.mark.parametrize("status", [301, 302, 401, 404, 500, 503])
def test_http_fetch_non_200_fails_closed_and_redirects_are_not_followed(status):
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(status, headers={"location": "https://evil.example/jwks"})

    with pytest.raises(AuthUnavailable) as e:
        http_fetch(URL, transport=transport(handler))
    assert e.value.reason == "jwks_http_status"
    assert seen == [URL]


def test_http_fetch_size_cap():
    t = transport(lambda r: httpx.Response(200, content=b"x" * 5000))
    with pytest.raises(AuthUnavailable) as e:
        http_fetch(URL, max_bytes=1000, transport=t)
    assert e.value.reason == "jwks_too_large"


@pytest.mark.parametrize("exc", [httpx.ConnectError("x"), httpx.ReadTimeout("x")])
def test_http_fetch_network_errors(exc):
    def handler(request):
        raise exc

    with pytest.raises(AuthUnavailable) as e:
        http_fetch(URL, transport=transport(handler))
    assert e.value.reason == "jwks_network"


def test_provider_with_real_http_fetch_path_via_transport(monkeypatch):
    body = jwks_document(A, rsa_key("rsa-1"))
    t = transport(lambda r: httpx.Response(200, content=body))
    p = JwksProvider(URL, fetch=lambda url: http_fetch(url, transport=t))
    assert p.get_key("key-a") is not None and p.get_key("rsa-1") is not None
