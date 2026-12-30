"""Application settings, read from environment variables and the repo-root `.env` file.

Design: one typed `Settings` object instead of `os.getenv(...)` calls scattered around the code.
Other modules never read the environment themselves; they receive `Settings` (dependency injection),
so tests can pass in their own settings without touching real env vars.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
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
    # Signs session tokens. Anyone with it could forge a login, so it must be long and random.
    jwt_secret: SecretStr

    app_name: str = "SpendSense"
    app_version: str = "0.1.0"
    frontend_origin: str = "http://localhost:3000"
    tz: str = "Asia/Kolkata"

    # Login sessions
    session_days: int = 7
    # True in production (HTTPS): the browser then sends the cookie only over HTTPS.
    cookie_secure: bool = False

    @field_validator("jwt_secret")
    @classmethod
    def _jwt_secret_is_strong(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:  # also rejects placeholders like "change-me"
            raise ValueError(
                "JWT_SECRET must be a random string of at least 32 characters. Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        return value


@lru_cache
def get_settings() -> Settings:
    """Build Settings once and reuse it (reading `.env` on every request would be wasteful)."""
    return Settings()
