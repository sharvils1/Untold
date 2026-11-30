import pytest
from envutil import env

from app.config import ConfigError, get_database_settings, get_settings

URL = "postgresql://app_login:pw-0123456789@db.example.com:5432/postgres"


def names(e: ConfigError) -> set[str]:
    return {n for n, _ in e.problems}


def load(**values):
    with env(**values):
        return get_database_settings(env_file=None)


def test_defaults():
    s = load(DATABASE_URL=URL)
    assert (s.db_pool_min_size, s.db_pool_max_size) == (1, 10)
    assert (s.db_connect_timeout, s.db_pool_timeout, s.db_statement_timeout_ms) == (5, 5.0, 5000)


def test_url_is_required_and_masked():
    with env(), pytest.raises(ConfigError) as e:
        get_database_settings(env_file=None)
    assert names(e.value) == {"DATABASE_URL"}
    s = load(DATABASE_URL=URL)
    assert "pw-0123456789" not in repr(s) and "pw-0123456789" not in str(s)


@pytest.mark.parametrize("bad", ["mysql://u:secret-pw-1@h/db", "not a url", "sqlite:///x.db"])
def test_url_must_be_postgres_and_error_hides_value(bad):
    with env(DATABASE_URL=bad), pytest.raises(ConfigError) as e:
        get_database_settings(env_file=None)
    assert names(e.value) == {"DATABASE_URL"}
    assert "secret-pw-1" not in str(e.value) and bad not in str(e.value)


@pytest.mark.parametrize(
    "var, value",
    [
        ("DB_POOL_MIN_SIZE", "-1"),
        ("DB_POOL_MIN_SIZE", "21"),
        ("DB_POOL_MIN_SIZE", "x"),
        ("DB_POOL_MAX_SIZE", "0"),
        ("DB_POOL_MAX_SIZE", "51"),
        ("DB_CONNECT_TIMEOUT", "0"),
        ("DB_POOL_TIMEOUT", "0"),
        ("DB_POOL_TIMEOUT", "nan-ish"),
        ("DB_STATEMENT_TIMEOUT_MS", "10"),
        ("DB_STATEMENT_TIMEOUT_MS", "999999"),
    ],
)
def test_pool_settings_are_bounded(var, value):
    with env(DATABASE_URL=URL, **{var: value}), pytest.raises(ConfigError) as e:
        get_database_settings(env_file=None)
    assert names(e.value) == {var}


def test_max_size_must_not_be_below_min_size():
    with env(DATABASE_URL=URL, DB_POOL_MIN_SIZE="5", DB_POOL_MAX_SIZE="2"):
        with pytest.raises(ConfigError) as e:
            get_database_settings(env_file=None)
    assert names(e.value) == {"DB_POOL_MAX_SIZE"}


def test_database_settings_are_independent_of_core_startup():
    with env(DATABASE_URL="garbage", DB_POOL_MAX_SIZE="0"):
        get_settings(env_file=None)  # core settings ignore database configuration
