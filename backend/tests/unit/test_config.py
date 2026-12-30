import pytest
from pydantic import ValidationError

from app.config import Settings
from tests.conftest import TEST_JWT_SECRET


def test_database_url_is_hidden_when_printed() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://u:secret-pw@host/db",
        jwt_secret=TEST_JWT_SECRET,
        _env_file=None,
    )

    assert "secret-pw" not in str(settings)
    assert "secret-pw" not in repr(settings.database_url)
    assert settings.database_url.get_secret_value().endswith("secret-pw@host/db")


def test_missing_database_url_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)


@pytest.mark.parametrize("weak", ["change-me", "short-secret"])
def test_weak_jwt_secret_is_refused(weak: str) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET must be a random string"):
        Settings(database_url="postgresql+asyncpg://u:p@h/d", jwt_secret=weak, _env_file=None)


def test_jwt_secret_is_hidden_when_printed() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://u:p@h/d", jwt_secret=TEST_JWT_SECRET, _env_file=None
    )
    assert TEST_JWT_SECRET not in str(settings)
