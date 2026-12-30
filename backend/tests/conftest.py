"""Shared test setup. pytest loads this file automatically before any test.

Tests never touch the real Neon database: they use a dummy URL (nothing listens on port 1)
and replace the database session with fakes where a route needs one.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

TEST_DATABASE_URL = "postgresql+asyncpg://test:test@127.0.0.1:1/test"
TEST_JWT_SECRET = "test-only-jwt-secret-at-least-32-characters"

# Must run before `app.main` is imported: its module-level `app = create_app()` reads Settings.
# A real environment variable beats `.env`, so this keeps tests away from your Neon database.
os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)
os.environ.setdefault("JWT_SECRET", TEST_JWT_SECRET)

from app.config import Settings  # noqa: E402  (import after setting the env var, on purpose)
from app.main import create_app  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    # _env_file=None: ignore `.env`, so the test result never depends on your machine.
    return Settings(database_url=TEST_DATABASE_URL, jwt_secret=TEST_JWT_SECRET, _env_file=None)


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    """A fresh app per test (the create_app() factory pays off here)."""
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """Calls the app in-process (no real server). `with` runs the lifespan startup/shutdown."""
    with TestClient(app) as test_client:
        yield test_client
