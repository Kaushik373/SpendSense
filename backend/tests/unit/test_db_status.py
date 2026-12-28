"""Unit test for the service on its own: no FastAPI, no HTTP, no real database."""

from datetime import UTC, datetime
from types import SimpleNamespace

from app.services.db_status import DbStatus, get_db_status
from tests.fakes import FakeSession


async def test_get_db_status_maps_row_to_dbstatus() -> None:
    when = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
    session = FakeSession(
        row=SimpleNamespace(server_time=when, postgres_version="18.7", pgvector_enabled=False)
    )

    status = await get_db_status(session)  # type: ignore[arg-type]  (fake, not a real AsyncSession)

    assert status == DbStatus(server_time=when, postgres_version="18.7", pgvector_enabled=False)
    assert len(session.executed) == 1  # exactly one round trip to the database
