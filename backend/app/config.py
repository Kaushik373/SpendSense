"""Application settings, read from environment variables and the repo-root `.env` file.

Design: one typed `Settings` object instead of `os.getenv(...)` calls scattered around the code.
Other modules never read the environment themselves; they receive `Settings` (dependency injection),
so tests can pass in their own settings without touching real env vars.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> parents[2] is the repo root, where `.env` lives.
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        # `.env` holds settings for later milestones; ignore the ones we don't model yet.
        extra="ignore",
    )

    # Required (no default): the app refuses to start without it.
    # SecretStr hides the value when printed/logged: it shows as '**********'.
    database_url: SecretStr

    app_name: str = "SpendSense"
    app_version: str = "0.1.0"
    frontend_origin: str = "http://localhost:3000"
    tz: str = "Asia/Kolkata"


@lru_cache
def get_settings() -> Settings:
    """Build Settings once and reuse it (reading `.env` on every request would be wasteful)."""
    return Settings()
