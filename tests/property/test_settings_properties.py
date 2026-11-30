from envutil import VALID_OPENAI, VALID_SUPABASE, env
from hypothesis import given, settings
from hypothesis import strategies as st

from app.config import (
    ConfigError,
    get_openai_settings,
    get_settings,
    get_supabase_settings,
)

# 16+ hex chars cannot collide with variable names or reason text,
# so finding one in an error message is a real leak.
TOKEN = st.text(alphabet="0123456789abcdef", min_size=16, max_size=40)
ANY_VALUE = st.text(min_size=1, max_size=60).filter(lambda s: "\x00" not in s and s.strip())
CFG = settings(max_examples=200, deadline=None)


@CFG
@given(TOKEN)
def test_invalid_core_value_never_appears_in_error(tok):
    with env(APP_ENV=tok):
        try:
            get_settings(env_file=None)
        except ConfigError as e:
            assert tok not in str(e) and tok not in repr(e)
            assert {n for n, _ in e.problems} == {"APP_ENV"}
        else:
            raise AssertionError("a 16+ hex APP_ENV must be rejected")


@CFG
@given(ANY_VALUE)
def test_core_loading_never_raises_anything_but_config_error(value):
    for var in ("APP_ENV", "LOG_LEVEL"):
        with env(**{var: value}):
            try:
                get_settings(env_file=None)
            except ConfigError:
                pass


@CFG
@given(ANY_VALUE, ANY_VALUE)
def test_supabase_loading_never_raises_anything_but_config_error(url, db):
    with env(**{**VALID_SUPABASE, "SUPABASE_URL": url, "DATABASE_URL": db}):
        try:
            get_supabase_settings(env_file=None)
        except ConfigError as e:
            assert {n for n, _ in e.problems} <= {"SUPABASE_URL", "DATABASE_URL"}


@CFG
@given(TOKEN, TOKEN)
def test_malformed_supabase_values_never_leak(url_tok, db_tok):
    with env(
        **{**VALID_SUPABASE, "SUPABASE_URL": url_tok, "DATABASE_URL": f"mysql://u:{db_tok}@h/d"}
    ):
        try:
            get_supabase_settings(env_file=None)
        except ConfigError as e:
            text = str(e) + repr(e)
            assert url_tok not in text and db_tok not in text
        else:
            raise AssertionError("malformed values must be rejected")


@CFG
@given(TOKEN, TOKEN, TOKEN, TOKEN)
def test_valid_supabase_secrets_load_and_stay_masked(anon, service, db_pw, jwt):
    values = {
        "SUPABASE_URL": "https://proj.supabase.co",
        "SUPABASE_ANON_KEY": anon,
        "SUPABASE_SERVICE_ROLE_KEY": service,
        "DATABASE_URL": f"postgresql://u:{db_pw}@h/d",
        "SUPABASE_JWT_SECRET": jwt,
    }
    with env(**values):
        s = get_supabase_settings(env_file=None)
    shown = repr(s) + str(s)
    for secret in (anon, service, db_pw, jwt):
        assert secret not in shown
    assert s.supabase_service_role_key.get_secret_value() == service


@CFG
@given(TOKEN, TOKEN)
def test_openai_key_never_leaks_when_model_missing(key, _):
    with env(OPENAI_API_KEY=key):
        try:
            get_openai_settings(env_file=None)
        except ConfigError as e:
            assert key not in str(e) and key not in repr(e)
            assert {n for n, _r in e.problems} == {"OPENAI_IMAGE_MODEL"}
        else:
            raise AssertionError("model is required")


@CFG
@given(st.sets(st.sampled_from(sorted(VALID_SUPABASE)), min_size=1))
def test_missing_supabase_variables_are_exactly_the_ones_reported(drop):
    values = {k: v for k, v in VALID_SUPABASE.items() if k not in drop}
    with env(**values):
        try:
            get_supabase_settings(env_file=None)
        except ConfigError as e:
            assert {n for n, _r in e.problems} == drop
        else:
            raise AssertionError("dropped variables must be reported")


@CFG
@given(st.sets(st.sampled_from(sorted(VALID_OPENAI))))
def test_openai_missing_reported_exactly(drop):
    values = {k: v for k, v in VALID_OPENAI.items() if k not in drop}
    with env(**values):
        if not drop:
            get_openai_settings(env_file=None)
            return
        try:
            get_openai_settings(env_file=None)
        except ConfigError as e:
            assert {n for n, _r in e.problems} == drop
        else:
            raise AssertionError("missing variables must be reported")
