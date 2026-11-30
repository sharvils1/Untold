import pytest
from pydantic import ValidationError

from app.config import Settings


def test_default_env_is_development(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    assert Settings(_env_file=None).app_env == "development"


def test_reads_app_env_from_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    assert Settings(_env_file=None).app_env == "production"


def test_invalid_app_env_is_rejected(monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging-ish")
    with pytest.raises(ValidationError) as e:
        Settings(_env_file=None)
    assert "app_env" in str(e.value)


def test_env_file_is_read_and_unrelated_keys_ignored(tmp_path, monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    f = tmp_path / ".env"
    f.write_text("APP_ENV=test\nOPENAI_API_KEY=placeholder\n")
    assert Settings(_env_file=f).app_env == "test"
