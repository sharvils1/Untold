import json
import uuid

from authutil import (
    Clock,
    FakeFetch,
    b64,
    ec_key,
    jwks_document,
    make_claims,
    make_verifier,
    sign,
    unb64,
)
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from app.auth.errors import AuthError
from app.auth.jwks import JwksProvider

KEY = ec_key("ec-1")
VERIFIER, _, _ = make_verifier(KEY)
CFG = settings(max_examples=200, deadline=None)
HEX = st.text(alphabet="0123456789abcdef", min_size=16, max_size=40)
B64URL = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"


@CFG
@given(st.text(max_size=300))
def test_arbitrary_text_is_never_authenticated_and_only_raises_auth_error(text):
    try:
        VERIFIER.verify(text)
    except AuthError:
        return
    raise AssertionError("arbitrary text must not authenticate")


@CFG
@given(st.lists(HEX, min_size=3, max_size=3))
def test_dotted_garbage_is_rejected_and_never_echoed(parts):
    token = ".".join(parts)
    try:
        VERIFIER.verify(token)
    except AuthError as e:
        assert token not in str(e) and token not in repr(e)
        for p in parts:
            assert p not in str(e)
    else:
        raise AssertionError("garbage must not authenticate")


@CFG
@given(st.binary(max_size=200), st.binary(max_size=200), st.binary(max_size=100))
def test_well_formed_base64_garbage_is_rejected(h, p, s):
    try:
        VERIFIER.verify(f"{b64(h)}.{b64(p)}.{b64(s)}")
    except AuthError:
        return
    raise AssertionError("must not authenticate")


@CFG
@given(st.uuids())
def test_forged_subject_with_original_signature_is_rejected(new_sub):
    assume(str(new_sub) != "11111111-2222-4333-8444-555555555555")
    head, payload, sig = sign(make_claims(), KEY).split(".")
    forged = {**json.loads(unb64(payload)), "sub": str(new_sub)}
    try:
        VERIFIER.verify(f"{head}.{b64(forged)}.{sig}")
    except AuthError as e:
        assert e.reason == "bad_signature"
    else:
        raise AssertionError("forged payload must not authenticate")


@CFG
@given(st.integers(min_value=0, max_value=84), st.sampled_from(B64URL))
def test_any_single_character_change_in_the_signature_is_rejected(index, char):
    head, payload, sig = sign(make_claims(), KEY).split(".")
    assume(sig[index] != char)  # index < len-1: the last char holds unused padding bits
    mutated = sig[:index] + char + sig[index + 1 :]
    try:
        VERIFIER.verify(f"{head}.{payload}.{mutated}")
    except AuthError:
        return
    raise AssertionError("tampered signature must not authenticate")


@CFG
@given(st.integers(min_value=60, max_value=10**6))
def test_future_expiry_is_valid(delta):
    import time

    token = sign(make_claims(exp=int(time.time()) + delta), KEY)
    assert VERIFIER.verify(token).user_id == uuid.UUID("11111111-2222-4333-8444-555555555555")


@CFG
@given(st.integers(min_value=60, max_value=10**6))
def test_past_expiry_is_rejected(delta):
    import time

    try:
        VERIFIER.verify(sign(make_claims(exp=int(time.time()) - delta), KEY))
    except AuthError as e:
        assert e.reason == "expired"
    else:
        raise AssertionError("expired token accepted")


@CFG
@given(st.text(min_size=1, max_size=60))
def test_any_other_issuer_is_rejected(iss):
    assume(iss != "https://proj.supabase.co/auth/v1")
    try:
        VERIFIER.verify(sign(make_claims(iss=iss), KEY))
    except AuthError as e:
        assert e.reason == "bad_issuer"
    else:
        raise AssertionError("foreign issuer accepted")


@CFG
@given(st.text(min_size=1, max_size=60))
def test_any_other_audience_is_rejected(aud):
    assume(aud != "authenticated")
    try:
        VERIFIER.verify(sign(make_claims(aud=aud), KEY))
    except AuthError as e:
        assert e.reason == "bad_audience"
    else:
        raise AssertionError("foreign audience accepted")


@CFG
@given(
    st.lists(
        st.tuples(
            st.sampled_from(["ec-1", "unknown-1", "unknown-2", "x"]),
            st.floats(min_value=0, max_value=100),
        ),
        max_size=40,
    )
)
def test_jwks_fetches_are_rate_limited_for_any_request_pattern(steps):
    """No sequence of lookups can trigger more than one fetch per `min_refetch` window."""
    clock, fetch = Clock(0.0), FakeFetch(jwks_document(KEY))
    provider = JwksProvider(
        "https://x.example/jwks", fetch=fetch, clock=clock, ttl=600, min_refetch=30
    )
    for kid, advance in steps:
        clock.t += advance
        try:
            provider.get_key(kid)
        except AuthError:
            pass
    assert fetch.calls <= 1 + int(clock.t // 30)


@CFG
@given(
    st.lists(
        st.tuples(
            st.sampled_from(["unknown-1", "unknown-2", "ec-1"]), st.floats(min_value=0, max_value=5)
        ),
        max_size=40,
    )
)
def test_known_key_keeps_working_while_unknown_kids_are_probed(steps):
    clock, fetch = Clock(0.0), FakeFetch(jwks_document(KEY))
    provider = JwksProvider(
        "https://x.example/jwks", fetch=fetch, clock=clock, ttl=600, min_refetch=30
    )
    provider.get_key("ec-1")
    for kid, advance in steps:  # total time stays well below the ttl
        clock.t += advance
        try:
            provider.get_key(kid)
        except AuthError:
            assert kid != "ec-1"
    assert provider.get_key("ec-1") is not None
