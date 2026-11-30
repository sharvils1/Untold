import pytest
from envutil import env

from app.config import ConfigError, get_auth_settings

URL = "https://proj.supabase.co"
SECRET = "x" * 40


def names(e: ConfigError) -> set[str]:
    return {n for n, _ in e.problems}


def load(**values):
    with env(**values):
        return get_auth_settings(env_file=None)


def test_defaults_derive_issuer_and_jwks_url():
    s = load(SUPABASE_URL=URL)
    assert s.supabase_auth_mode == "jwks"
    assert s.algorithms == ("ES256",)
    assert s.supabase_jwt_audience == "authenticated"
    assert s.issuer == "https://proj.supabase.co/auth/v1"
    assert s.jwks_url == "https://proj.supabase.co/auth/v1/.well-known/jwks.json"


def test_trailing_slash_in_project_url_is_normalised():
    assert load(SUPABASE_URL=URL + "/").issuer == "https://proj.supabase.co/auth/v1"


def test_only_supabase_url_is_required_in_jwks_mode():
    with env(), pytest.raises(ConfigError) as e:
        get_auth_settings(env_file=None)
    assert names(e.value) == {"SUPABASE_URL"}


def test_overrides():
    s = load(
        SUPABASE_URL=URL,
        SUPABASE_JWT_ISSUER="https://issuer.example/auth/v1",
        SUPABASE_JWKS_URL="https://keys.example/jwks.json",
        SUPABASE_JWT_AUDIENCE="custom",
    )
    assert s.issuer == "https://issuer.example/auth/v1"
    assert s.jwks_url == "https://keys.example/jwks.json"
    assert s.supabase_jwt_audience == "custom"


def test_rs256_only_when_explicitly_listed_case_insensitive():
    assert load(SUPABASE_URL=URL, SUPABASE_JWT_ALGORITHMS="es256, rs256").algorithms == (
        "ES256",
        "RS256",
    )


@pytest.mark.parametrize("algs", ["HS256", "none", "ES256,HS256", "ES384", ",", "RS512"])
def test_jwks_mode_rejects_other_algorithms(algs):
    with env(SUPABASE_URL=URL, SUPABASE_JWT_ALGORITHMS=algs), pytest.raises(ConfigError) as e:
        get_auth_settings(env_file=None)
    assert names(e.value) == {"SUPABASE_JWT_ALGORITHMS"}


def test_hs256_requires_explicit_mode_and_secret():
    with env(SUPABASE_URL=URL, SUPABASE_AUTH_MODE="hs256"), pytest.raises(ConfigError) as e:
        get_auth_settings(env_file=None)
    assert names(e.value) == {"SUPABASE_JWT_SECRET"}


def test_hs256_short_secret_is_rejected_without_leaking_it():
    short = "tooshort-secret-value"
    with (
        env(SUPABASE_URL=URL, SUPABASE_AUTH_MODE="hs256", SUPABASE_JWT_SECRET=short),
        pytest.raises(ConfigError) as e,
    ):
        get_auth_settings(env_file=None)
    assert short not in str(e.value) and short not in repr(e.value)


def test_hs256_valid_and_secret_masked():
    s = load(SUPABASE_URL=URL, SUPABASE_AUTH_MODE="hs256", SUPABASE_JWT_SECRET=SECRET)
    assert s.algorithms == ("HS256",)
    assert SECRET not in repr(s) and SECRET not in str(s)


def test_hs256_mode_ignores_the_algorithm_list():
    s = load(
        SUPABASE_URL=URL,
        SUPABASE_AUTH_MODE="hs256",
        SUPABASE_JWT_SECRET=SECRET,
        SUPABASE_JWT_ALGORITHMS="ES256",
    )
    assert s.algorithms == ("HS256",)


def test_jwks_mode_does_not_need_or_use_a_secret():
    assert load(SUPABASE_URL=URL).supabase_jwt_secret is None


def test_unknown_mode_rejected():
    with env(SUPABASE_URL=URL, SUPABASE_AUTH_MODE="any"), pytest.raises(ConfigError) as e:
        get_auth_settings(env_file=None)
    assert names(e.value) == {"SUPABASE_AUTH_MODE"}


@pytest.mark.parametrize("var", ["SUPABASE_URL", "SUPABASE_JWKS_URL"])
@pytest.mark.parametrize("bad", ["http://remote.example.com", "ftp://x.example", "nonsense"])
def test_urls_must_be_https_or_localhost(var, bad):
    values = {"SUPABASE_URL": URL, var: bad}
    with env(**values), pytest.raises(ConfigError) as e:
        get_auth_settings(env_file=None)
    assert names(e.value) == {var}


def test_localhost_http_is_allowed_for_local_supabase():
    assert load(SUPABASE_URL="http://localhost:54321").issuer == "http://localhost:54321/auth/v1"


def test_auth_settings_are_not_loaded_by_core_startup():
    from app.config import get_settings

    with env(SUPABASE_AUTH_MODE="hs256"):  # would be invalid for auth (no secret)
        get_settings(env_file=None)
