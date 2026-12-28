"""Route tests for GET /api/db-check, with the database session replaced by a fake.

`app.dependency_overrides[get_session]` tells FastAPI: whenever a route asks for
`Depends(get_session)`, use this function instead. No route code changes.
"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_session
from tests.fakes import FakeSession


def use_session(app: FastAPI, session: FakeSession) -> None:
    async def override() -> AsyncIterator[FakeSession]:
        yield session

    app.dependency_overrides[get_session] = override


def test_db_check_returns_status_from_database(app: FastAPI, client: TestClient) -> None:
    row = SimpleNamespace(
        server_time=datetime(2026, 12, 28, 12, 0, tzinfo=UTC),
        postgres_version="18.7",
        pgvector_enabled=True,
    )
    use_session(app, FakeSession(row=row))

    response = client.get("/api/db-check")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "server_time": "2026-12-28T12:00:00Z",
        "postgres_version": "18.7",
        "pgvector_enabled": True,
    }


def test_db_check_returns_503_when_database_unreachable(app: FastAPI, client: TestClient) -> None:
    use_session(app, FakeSession(error=ConnectionRefusedError("refused")))

    response = client.get("/api/db-check")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database is unreachable"}
