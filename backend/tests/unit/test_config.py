import pytest
from pydantic import ValidationError

from app.config import Settings


def test_database_url_is_hidden_when_printed() -> None:
    settings = Settings(database_url="postgresql+asyncpg://u:secret-pw@host/db", _env_file=None)

    assert "secret-pw" not in str(settings)
    assert "secret-pw" not in repr(settings.database_url)
    assert settings.database_url.get_secret_value().endswith("secret-pw@host/db")


def test_missing_database_url_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)
