import uuid

import jwt
import pytest
from authutil import (
    AUDIENCE,
    ISSUER,
    SUB,
    b64,
    ec_key,
    hs256_manual,
    make_claims,
    make_verifier,
    public_pem,
    rsa_key,
    sign,
    unb64,
    unsigned,
)

from app.auth.errors import AuthError, AuthUnavailable
from app.auth.verifier import AuthUser, TokenVerifier

KEY = ec_key("ec-1")
SECRET = "legacy-shared-secret-0123456789-abcdef"


def reason(verifier, token) -> str:
    with pytest.raises(AuthError) as e:
        verifier.verify(token)
    return e.value.reason


# ---- valid tokens ---------------------------------------------------------------------------
def test_valid_es256_token():
    v, _, _ = make_verifier(KEY)
    user = v.verify(sign(make_claims(), KEY))
    assert user == AuthUser(user_id=uuid.UUID(SUB), email="user@example.com")


def test_rs256_rejected_unless_explicitly_configured():
    rsa = rsa_key("rsa-1")
    v, _, _ = make_verifier(KEY, rsa)
    assert reason(v, sign(make_claims(), rsa)) == "alg_not_allowed"


def test_rs256_accepted_when_configured():
    rsa = rsa_key("rsa-1")
    v, _, _ = make_verifier(KEY, rsa, algorithms=("ES256", "RS256"))
    assert v.verify(sign(make_claims(), rsa)).user_id == uuid.UUID(SUB)


def test_email_is_optional_and_audience_list_is_accepted():
    v, _, _ = make_verifier(KEY)
    user = v.verify(sign(make_claims(email=None, aud=[AUDIENCE, "other"]), KEY))
    assert user.email is None


# ---- negative: time -------------------------------------------------------------------------
def test_expired_token():
    v, _, _ = make_verifier(KEY)
    assert reason(v, sign(make_claims(exp=1_000_000), KEY)) == "expired"


def test_token_not_yet_valid():
    v, _, _ = make_verifier(KEY)
    import time

    assert reason(v, sign(make_claims(nbf=int(time.time()) + 3600), KEY)) == "not_yet_valid"


# ---- negative: claims -----------------------------------------------------------------------
@pytest.mark.parametrize("claim", ["exp", "sub", "iss", "aud"])
def test_required_claim_missing(claim):
    v, _, _ = make_verifier(KEY)
    assert reason(v, sign(make_claims(**{claim: None}), KEY)) == "missing_claim"


def test_wrong_issuer():
    v, _, _ = make_verifier(KEY)
    assert reason(v, sign(make_claims(iss="https://evil.example/auth/v1"), KEY)) == "bad_issuer"


def test_wrong_audience():
    v, _, _ = make_verifier(KEY)
    assert reason(v, sign(make_claims(aud="service_role"), KEY)) == "bad_audience"


@pytest.mark.parametrize("sub", ["not-a-uuid", "", "12345", "x" * 40])
def test_subject_must_be_a_uuid(sub):
    v, _, _ = make_verifier(KEY)
    assert reason(v, sign(make_claims(sub=sub), KEY)) == "bad_subject"


# ---- negative: signature --------------------------------------------------------------------
def test_tampered_payload_fails_signature():
    v, _, _ = make_verifier(KEY)
    head, payload, sig = sign(make_claims(), KEY).split(".")
    forged = {**__import__("json").loads(unb64(payload)), "sub": str(uuid.uuid4())}
    assert reason(v, f"{head}.{b64(forged)}.{sig}") == "bad_signature"


def test_tampered_signature():
    v, _, _ = make_verifier(KEY)
    head, payload, sig = sign(make_claims(), KEY).split(".")
    flipped = ("A" if sig[3] != "A" else "B").join([sig[:3], sig[4:]])
    assert reason(v, f"{head}.{payload}.{flipped}") in {"bad_signature", "malformed"}


def test_signed_by_a_different_key_with_a_known_kid():
    v, _, _ = make_verifier(KEY)
    attacker = ec_key("attacker")
    assert reason(v, sign(make_claims(), attacker, kid="ec-1")) == "bad_signature"


@pytest.mark.parametrize("alg", ["none", "None", "NONE", "nOnE"])
def test_unsigned_tokens_are_rejected(alg):
    v, _, _ = make_verifier(KEY)
    assert reason(v, unsigned(make_claims(), kid="ec-1", alg=alg)) == "alg_not_allowed"


def test_unsigned_token_with_empty_alg_and_signature_stripped():
    v, _, _ = make_verifier(KEY)
    head, payload, _ = sign(make_claims(), KEY).split(".")
    assert reason(v, f"{head}.{payload}.") in {"malformed", "bad_signature"}


def test_hs256_algorithm_confusion_with_public_key_as_secret():
    v, _, _ = make_verifier(KEY)
    token = hs256_manual(make_claims(), public_pem(KEY), kid="ec-1")
    assert reason(v, token) == "alg_not_allowed"


def test_header_alg_must_match_the_key_type():
    """ES256 header pointing at an RSA key id is refused before any signature check."""
    rsa = rsa_key("rsa-1")
    v, _, _ = make_verifier(KEY, rsa, algorithms=("ES256", "RS256"))
    assert reason(v, sign(make_claims(), KEY, kid="rsa-1")) == "key_alg_mismatch"


def test_p384_key_is_not_accepted_for_es256():
    p384 = ec_key("ec-384", "P-384")
    v, _, _ = make_verifier(p384)
    assert reason(v, sign(make_claims(), KEY, kid="ec-384")) == "key_alg_mismatch"


@pytest.mark.filterwarnings("ignore:The RSA key is 1024")
def test_weak_rsa_key_is_refused():
    weak = rsa_key("rsa-weak", 1024)
    v, _, _ = make_verifier(weak, algorithms=("ES256", "RS256"))
    assert reason(v, sign(make_claims(), weak)) == "key_alg_mismatch"


def test_token_without_kid_is_refused():
    v, fetch, _ = make_verifier(KEY)
    assert reason(v, sign(make_claims(), KEY, kid=None)) == "missing_kid"
    assert fetch.calls == 0


def test_jku_and_embedded_jwk_headers_are_ignored():
    """A token cannot supply its own key: only the configured JWKS is trusted."""
    v, _, _ = make_verifier(KEY)
    attacker = ec_key("attacker")
    token = jwt.encode(
        make_claims(),
        attacker.private,
        algorithm="ES256",
        headers={"kid": "ec-1", "jwk": attacker.jwk, "jku": "https://evil.example/jwks.json"},
    )
    assert reason(v, token) == "bad_signature"


# ---- negative: malformed --------------------------------------------------------------------
@pytest.mark.parametrize(
    "token",
    ["", " ", "abc", "a.b", "a.b.c", "....", "é.é.é", "\x00.\x00.\x00", "a" * 9000, "e30.e30.e30"],
)
def test_malformed_tokens(token):
    v, _, _ = make_verifier(KEY)
    assert reason(v, token) in {"malformed", "alg_not_allowed"}


def test_non_string_token():
    v, _, _ = make_verifier(KEY)
    with pytest.raises(AuthError):
        v.verify(None)  # type: ignore[arg-type]


# ---- error hygiene --------------------------------------------------------------------------
def test_errors_never_contain_the_token():
    v, _, _ = make_verifier(KEY)
    token = sign(make_claims(exp=1), KEY)
    with pytest.raises(AuthError) as e:
        v.verify(token)
    assert token not in str(e.value) and token not in repr(e.value)
    assert e.value.__cause__ is None


# ---- legacy HS256 mode ----------------------------------------------------------------------
def hs_verifier() -> TokenVerifier:
    return TokenVerifier(
        issuer=ISSUER, audience=AUDIENCE, algorithms=("HS256",), shared_secret=SECRET
    )


def test_hs256_valid():
    token = jwt.encode(make_claims(), SECRET, algorithm="HS256")
    assert hs_verifier().verify(token).user_id == uuid.UUID(SUB)


def test_hs256_wrong_secret():
    token = jwt.encode(make_claims(), "another-secret-0123456789-abcdefghij", algorithm="HS256")
    assert reason(hs_verifier(), token) == "bad_signature"


def test_hs256_mode_rejects_asymmetric_and_unsigned_tokens():
    assert reason(hs_verifier(), sign(make_claims(), KEY)) == "alg_not_allowed"
    assert reason(hs_verifier(), unsigned(make_claims())) == "alg_not_allowed"


def test_hs256_mode_still_checks_claims():
    expired = jwt.encode(make_claims(exp=1), SECRET, algorithm="HS256")
    assert reason(hs_verifier(), expired) == "expired"
    wrong_aud = jwt.encode(make_claims(aud="x"), SECRET, algorithm="HS256")
    assert reason(hs_verifier(), wrong_aud) == "bad_audience"


def test_jwks_mode_rejects_hs256_tokens_even_if_secret_known():
    v, _, _ = make_verifier(KEY)
    assert reason(v, jwt.encode(make_claims(), SECRET, algorithm="HS256")) == "alg_not_allowed"


# ---- construction rules ---------------------------------------------------------------------
def test_construction_requires_exactly_one_trust_source():
    from app.auth.jwks import JwksProvider

    j = JwksProvider("https://x.example/jwks")
    with pytest.raises(ValueError):
        TokenVerifier(issuer="i", audience="a", algorithms=("ES256",))
    with pytest.raises(ValueError):
        TokenVerifier(issuer="i", audience="a", algorithms=("ES256",), jwks=j, shared_secret="s")


@pytest.mark.parametrize("algs", [("HS256",), ("none",), (), ("ES256", "HS256")])
def test_jwks_mode_refuses_non_asymmetric_algorithms(algs):
    from app.auth.jwks import JwksProvider

    with pytest.raises(ValueError):
        TokenVerifier(
            issuer="i", audience="a", algorithms=algs, jwks=JwksProvider("https://x.example/j")
        )


def test_shared_secret_mode_refuses_other_algorithms():
    with pytest.raises(ValueError):
        TokenVerifier(issuer="i", audience="a", algorithms=("ES256",), shared_secret=SECRET)


def test_unavailable_is_an_auth_error_subclass_so_it_can_never_pass_as_success():
    assert issubclass(AuthUnavailable, AuthError)
