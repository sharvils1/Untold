import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest
from envutil import VALID_OPENAI, VALID_SUPABASE, env
from fastapi.testclient import TestClient

from app.config import ConfigError
from app.main import create_app

API_DIR = Path(__file__).resolve().parents[2] / "services" / "api"
SECRET = "s3cr3t-value-should-never-appear"


def test_create_app_fails_fast_on_invalid_core_config():
    with env(APP_ENV="not-an-env"), pytest.raises(ConfigError) as e:
        create_app()
    assert "APP_ENV" in str(e.value)
    assert "not-an-env" not in str(e.value)


def test_health_works_with_no_supabase_or_openai_credentials():
    with env():
        client = TestClient(create_app())
        assert client.get("/api/health").json() == {"status": "ok"}


def test_health_works_when_supabase_and_openai_values_are_malformed():
    with env(
        SUPABASE_URL="garbage",
        DATABASE_URL="mysql://x",
        OPENAI_API_KEY="",
        OPENAI_IMAGE_MODEL="",
    ):
        client = TestClient(create_app())
        assert client.get("/api/health").status_code == 200


def test_health_works_with_all_credentials_present_and_leaks_none():
    with env(**{**VALID_SUPABASE, **VALID_OPENAI, "SUPABASE_SERVICE_ROLE_KEY": SECRET}):
        client = TestClient(create_app())
        r = client.get("/api/health")
    assert r.status_code == 200
    assert SECRET not in r.text and SECRET not in str(dict(r.headers))


def test_startup_log_contains_no_secrets(caplog):
    with env(**{**VALID_SUPABASE, **VALID_OPENAI, "OPENAI_API_KEY": SECRET}):
        with caplog.at_level(logging.INFO, logger="app"):
            create_app()
    assert "Configuration loaded" in caplog.text
    assert SECRET not in caplog.text


def test_process_exits_nonzero_naming_variable_but_not_value():
    """Real interpreter run: importing the app module with bad config must fail fast."""
    child_env = {**os.environ, "APP_ENV": "bogus-value-xyz"}
    r = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=API_DIR,
        env=child_env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode != 0
    assert "ConfigError" in r.stderr and "APP_ENV" in r.stderr
    assert "bogus-value-xyz" not in r.stderr and "bogus-value-xyz" not in r.stdout
