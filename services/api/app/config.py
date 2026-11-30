"""Environment-driven configuration.

- `Settings` (core) is validated at startup by `get_settings()`.
- `SupabaseSettings` and `OpenAISettings` are validated only when a module calls its
  loader, so unrelated functionality (e.g. /api/health) starts without those credentials.
- Errors name variables and reasons, never values. Secrets are `SecretStr`.
"""

import logging
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = REPO_ROOT / ".env"

log = logging.getLogger("app.config")


class ConfigError(Exception):
    """Invalid or missing configuration. Message lists variable names and reasons only."""

    def __init__(self, scope: str, problems: list[tuple[str, str]]):
        self.scope = scope
        self.problems = problems
        listed = "; ".join(f"{name} ({reason})" for name, reason in problems)
        super().__init__(f"Invalid {scope} configuration: {listed}")


class _Base(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=DEFAULT_ENV_FILE,
        extra="ignore",  # the shared .env holds variables for other scopes
        env_ignore_empty=True,  # `VAR=` in .env.example counts as unset
    )


class Settings(_Base):
    """Core application settings. Everything here is needed for the API to start."""

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper(cls, v: object) -> object:
        return v.upper() if isinstance(v, str) else v


class SupabaseSettings(_Base):
    """Required only by modules that use Supabase (auth, storage, database)."""

    supabase_url: str
    supabase_anon_key: SecretStr
    supabase_service_role_key: SecretStr
    database_url: SecretStr
    # Needed only if tokens are verified with HS256 (decided in task 1.3).
    supabase_jwt_secret: SecretStr | None = None

    @field_validator("supabase_url")
    @classmethod
    def _url(cls, v: str) -> str:
        u = urlparse(v)
        local = u.hostname in {"localhost", "127.0.0.1"}
        if (
            not u.hostname
            or u.scheme not in {"http", "https"}
            or (u.scheme == "http" and not local)
        ):
            raise ValueError("must be an https URL (http allowed only for localhost)")
        return v

    @field_validator("database_url")
    @classmethod
    def _db(cls, v: SecretStr) -> SecretStr:
        if urlparse(v.get_secret_value()).scheme not in {"postgresql", "postgres"}:
            raise ValueError("must be a postgresql:// URL")
        return v


class OpenAISettings(_Base):
    """Required only by the image generation module. Model must come from verified access."""

    openai_api_key: SecretStr
    openai_image_model: str


def _convert(scope: str, e: ValidationError) -> ConfigError:
    problems = []
    for err in e.errors(include_input=False, include_url=False):
        name = str(err["loc"][0]).upper() if err["loc"] else scope
        reason = "missing" if err["type"] == "missing" else err["msg"]
        problems.append((name, reason))
    return ConfigError(scope, problems)


def _load[T: BaseSettings](cls: type[T], scope: str, env_file: Path | None) -> T:
    try:
        return cls(_env_file=env_file)  # type: ignore[call-arg]
    except ValidationError as e:
        raise _convert(scope, e) from None  # `from None`: never chain the raw error


def get_settings(env_file: Path | None = DEFAULT_ENV_FILE) -> Settings:
    """Load core settings; raises ConfigError naming bad variables (no values)."""
    return _load(Settings, "application", env_file)


def get_supabase_settings(env_file: Path | None = DEFAULT_ENV_FILE) -> SupabaseSettings:
    return _load(SupabaseSettings, "supabase", env_file)


def get_openai_settings(env_file: Path | None = DEFAULT_ENV_FILE) -> OpenAISettings:
    return _load(OpenAISettings, "openai", env_file)
