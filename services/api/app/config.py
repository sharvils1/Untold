"""Environment-driven configuration. Values come from process env or the repo-root .env."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        extra="ignore",  # .env also holds variables for other modules (added by later tasks)
    )

    app_env: Literal["development", "test", "production"] = "development"


def get_settings() -> Settings:
    return Settings()
