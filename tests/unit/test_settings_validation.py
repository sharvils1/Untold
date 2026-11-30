import pytest
from envutil import VALID_OPENAI, VALID_SUPABASE, env

from app.config import (
    ConfigError,
    get_openai_settings,
    get_settings,
    get_supabase_settings,
)

SECRET = "s3cr3t-value-should-never-appear"


def names(e: ConfigError) -> set[str]:
    return {n for n, _ in e.problems}


# ---- core settings -------------------------------------------------------------------------
def test_core_defaults_with_empty_environment():
    with env():
        s = get_settings(env_file=None)
    assert (s.app_env, s.log_level) == ("development", "INFO")


def test_core_valid_values_and_case_insensitive_log_level():
    with env(APP_ENV="production", LOG_LEVEL="debug"):
        s = get_settings(env_file=None)
    assert (s.app_env, s.log_level) == ("production", "DEBUG")


def test_core_empty_value_is_treated_as_unset():
    with env(APP_ENV=""):
        assert get_settings(env_file=None).app_env == "development"


@pytest.mark.parametrize("var,bad", [("APP_ENV", "staging"), ("LOG_LEVEL", "LOUD")])
def test_core_malformed_value_names_variable_not_value(var, bad):
    with env(**{var: bad}), pytest.raises(ConfigError) as e:
        get_settings(env_file=None)
    assert names(e.value) == {var}
    assert bad not in str(e.value) and bad not in repr(e.value)
    assert e.value.__cause__ is None and e.value.__suppress_context__


def test_core_ignores_credentials_for_other_scopes():
    with env(**VALID_SUPABASE, **VALID_OPENAI):
        get_settings(env_file=None)


# ---- supabase ------------------------------------------------------------------------------
def test_supabase_valid():
    with env(**VALID_SUPABASE):
        s = get_supabase_settings(env_file=None)
    assert s.supabase_url == VALID_SUPABASE["SUPABASE_URL"]
    assert s.supabase_jwt_secret is None


def test_supabase_missing_names_every_missing_variable():
    with env(), pytest.raises(ConfigError) as e:
        get_supabase_settings(env_file=None)
    assert names(e.value) == {
        "SUPABASE_URL",
        "SUPABASE_ANON_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "DATABASE_URL",
    }
    assert all(reason == "missing" for _, reason in e.value.problems)


def test_supabase_partial_names_only_the_missing_one():
    values = {k: v for k, v in VALID_SUPABASE.items() if k != "DATABASE_URL"}
    with env(**values), pytest.raises(ConfigError) as e:
        get_supabase_settings(env_file=None)
    assert names(e.value) == {"DATABASE_URL"}


@pytest.mark.parametrize(
    "url", ["ftp://x.supabase.co", "http://remote.example.com", "not a url", "https://"]
)
def test_supabase_url_malformed(url):
    with env(**{**VALID_SUPABASE, "SUPABASE_URL": url}), pytest.raises(ConfigError) as e:
        get_supabase_settings(env_file=None)
    assert names(e.value) == {"SUPABASE_URL"}


def test_supabase_url_http_allowed_for_localhost():
    with env(**{**VALID_SUPABASE, "SUPABASE_URL": "http://localhost:54321"}):
        get_supabase_settings(env_file=None)


def test_database_url_malformed_does_not_leak_password():
    bad = f"mysql://user:{SECRET}@host/db"
    with env(**{**VALID_SUPABASE, "DATABASE_URL": bad}), pytest.raises(ConfigError) as e:
        get_supabase_settings(env_file=None)
    assert names(e.value) == {"DATABASE_URL"}
    assert SECRET not in str(e.value) and SECRET not in repr(e.value)


def test_secrets_are_masked_in_repr():
    with env(**{**VALID_SUPABASE, "SUPABASE_SERVICE_ROLE_KEY": SECRET}):
        s = get_supabase_settings(env_file=None)
    assert SECRET not in repr(s) and SECRET not in str(s)
    assert s.supabase_service_role_key.get_secret_value() == SECRET


# ---- openai --------------------------------------------------------------------------------
def test_openai_valid():
    with env(**VALID_OPENAI):
        s = get_openai_settings(env_file=None)
    assert s.openai_image_model == "model-x"


def test_openai_missing_names_both_variables():
    with env(), pytest.raises(ConfigError) as e:
        get_openai_settings(env_file=None)
    assert names(e.value) == {"OPENAI_API_KEY", "OPENAI_IMAGE_MODEL"}


def test_openai_key_without_verified_model_fails_naming_model_only():
    with env(OPENAI_API_KEY=SECRET), pytest.raises(ConfigError) as e:
        get_openai_settings(env_file=None)
    assert names(e.value) == {"OPENAI_IMAGE_MODEL"}
    assert SECRET not in str(e.value)


def test_openai_key_masked_in_repr():
    with env(OPENAI_API_KEY=SECRET, OPENAI_IMAGE_MODEL="m"):
        s = get_openai_settings(env_file=None)
    assert SECRET not in repr(s)


# ---- .env file ------------------------------------------------------------------------------
def test_env_file_is_used_and_blank_lines_count_as_unset(tmp_path):
    f = tmp_path / ".env"
    f.write_text("APP_ENV=test\nOPENAI_API_KEY=\nOPENAI_IMAGE_MODEL=m\n")
    with env():
        assert get_settings(env_file=f).app_env == "test"
        with pytest.raises(ConfigError) as e:
            get_openai_settings(env_file=f)
    assert names(e.value) == {"OPENAI_API_KEY"}


def test_process_env_overrides_env_file(tmp_path):
    f = tmp_path / ".env"
    f.write_text("APP_ENV=test\n")
    with env(APP_ENV="production"):
        assert get_settings(env_file=f).app_env == "production"
