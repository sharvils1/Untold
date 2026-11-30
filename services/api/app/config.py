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

from pydantic import Field, SecretStr, ValidationError, ValidationInfo, field_validator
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


def _check_https_url(v: str) -> str:
    u = urlparse(v)
    local = u.hostname in {"localhost", "127.0.0.1"}
    if not u.hostname or u.scheme not in {"http", "https"} or (u.scheme == "http" and not local):
        raise ValueError("must be an https URL (http allowed only for localhost)")
    return v


class SupabaseSettings(_Base):
    """Required only by modules that use Supabase (storage, database)."""

    supabase_url: str
    supabase_anon_key: SecretStr
    supabase_service_role_key: SecretStr
    database_url: SecretStr
    # Token verification uses AuthSettings; this field remains for the legacy HS256 mode.
    supabase_jwt_secret: SecretStr | None = None

    @field_validator("supabase_url")
    @classmethod
    def _url(cls, v: str) -> str:
        return _check_https_url(v)

    @field_validator("database_url")
    @classmethod
    def _db(cls, v: SecretStr) -> SecretStr:
        if urlparse(v.get_secret_value()).scheme not in {"postgresql", "postgres"}:
            raise ValueError("must be a postgresql:// URL")
        return v


JWKS_ALGORITHMS = ("ES256", "RS256")  # the only asymmetric algorithms we will ever accept


class AuthSettings(_Base):
    """Token verification settings. Needs only SUPABASE_URL in the default JWKS mode.

    Modes: `jwks` (default, asymmetric keys fetched from the project) or `hs256`
    (legacy shared secret, must be chosen explicitly).
    """

    supabase_url: str
    supabase_auth_mode: Literal["jwks", "hs256"] = "jwks"
    # Comma-separated allowlist for jwks mode. RS256 is accepted only if listed here.
    supabase_jwt_algorithms: str = "ES256"
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_issuer: str | None = None  # default: <SUPABASE_URL>/auth/v1
    supabase_jwks_url: str | None = None  # default: <issuer>/.well-known/jwks.json
    supabase_jwt_secret: SecretStr | None = Field(default=None, validate_default=True)

    @field_validator("supabase_url", "supabase_jwks_url")
    @classmethod
    def _https(cls, v: str | None) -> str | None:
        return None if v is None else _check_https_url(v)

    @field_validator("supabase_jwt_algorithms")
    @classmethod
    def _algs(cls, v: str, info: ValidationInfo) -> str:
        if info.data.get("supabase_auth_mode") == "jwks":
            algs = [a.strip().upper() for a in v.split(",") if a.strip()]
            if not algs or any(a not in JWKS_ALGORITHMS for a in algs):
                raise ValueError("must list ES256 and/or RS256")
        return v

    @field_validator("supabase_jwt_secret")
    @classmethod
    def _secret(cls, v: SecretStr | None, info: ValidationInfo) -> SecretStr | None:
        if info.data.get("supabase_auth_mode") == "hs256":
            if v is None:
                raise ValueError("required when SUPABASE_AUTH_MODE=hs256")
            if len(v.get_secret_value()) < 32:
                raise ValueError("must be at least 32 characters")
        return v

    @property
    def algorithms(self) -> tuple[str, ...]:
        if self.supabase_auth_mode == "hs256":
            return ("HS256",)
        return tuple(
            a.strip().upper() for a in self.supabase_jwt_algorithms.split(",") if a.strip()
        )

    @property
    def issuer(self) -> str:
        return self.supabase_jwt_issuer or f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def jwks_url(self) -> str:
        return self.supabase_jwks_url or f"{self.issuer.rstrip('/')}/.well-known/jwks.json"


class DatabaseSettings(_Base):
    """Connection pool settings. Loaded only when the first database-backed request arrives.

    DATABASE_URL must use a restricted login role that can switch to `authenticated` and cannot
    switch to `service_role` (see database/README.md).
    """

    database_url: SecretStr
    db_pool_min_size: int = Field(default=1, ge=0, le=20)
    db_pool_max_size: int = Field(default=10, ge=1, le=50)
    db_connect_timeout: int = Field(default=5, ge=1, le=60)  # seconds, per connection attempt
    db_pool_timeout: float = Field(default=5.0, ge=0.1, le=60)  # seconds to wait for a connection
    db_statement_timeout_ms: int = Field(default=5000, ge=100, le=60000)

    @field_validator("database_url")
    @classmethod
    def _db(cls, v: SecretStr) -> SecretStr:
        if urlparse(v.get_secret_value()).scheme not in {"postgresql", "postgres"}:
            raise ValueError("must be a postgresql:// URL")
        return v

    @field_validator("db_pool_max_size")
    @classmethod
    def _max_ge_min(cls, v: int, info: ValidationInfo) -> int:
        if v < info.data.get("db_pool_min_size", 0):
            raise ValueError("must be at least DB_POOL_MIN_SIZE")
        return v


class OpenAISettings(_Base):
    """Required only by the image generation module. Model must come from verified access."""

    openai_api_key: SecretStr
    openai_image_model: str


class AISettings(_Base):
    """AI expression settings (spec 07). Everything is optional: a missing key or model switches
    that feature off (reported by /api/ai/status) and never stops the API. Limits are per user
    unless stated. The key is a SecretStr and is read only by the provider adapter.
    """

    openai_api_key: SecretStr | None = None
    openai_text_model: str | None = None
    openai_image_model: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    ai_text_timeout: float = Field(default=60.0, ge=1, le=300)
    ai_image_timeout: float = Field(default=150.0, ge=1, le=600)
    ai_image_size: str = Field(default="1024x1024", pattern=r"^\d{3,4}x\d{3,4}$")
    ai_image_quality: Literal["low", "medium", "high"] = "low"
    ai_per_minute: int = Field(default=3, ge=1, le=60)
    ai_per_hour: int = Field(default=5, ge=1, le=1000)
    ai_per_day: int = Field(default=20, ge=1, le=10000)
    ai_text_per_hour: int = Field(default=20, ge=1, le=1000)
    ai_daily_image_ceiling: int = Field(default=200, ge=1, le=1_000_000)
    ai_max_avatars: int = Field(default=12, ge=1, le=100)

    @field_validator("openai_base_url")
    @classmethod
    def _base(cls, v: str) -> str:
        return _check_https_url(v).rstrip("/")

    @property
    def text_enabled(self) -> bool:
        return self.openai_api_key is not None and bool(self.openai_text_model)

    @property
    def image_enabled(self) -> bool:
        return self.openai_api_key is not None and bool(self.openai_image_model)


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


def get_auth_settings(env_file: Path | None = DEFAULT_ENV_FILE) -> AuthSettings:
    return _load(AuthSettings, "auth", env_file)


def get_database_settings(env_file: Path | None = DEFAULT_ENV_FILE) -> DatabaseSettings:
    return _load(DatabaseSettings, "database", env_file)


def get_openai_settings(env_file: Path | None = DEFAULT_ENV_FILE) -> OpenAISettings:
    return _load(OpenAISettings, "openai", env_file)


def get_ai_settings(env_file: Path | None = DEFAULT_ENV_FILE) -> AISettings:
    return _load(AISettings, "ai", env_file)
