"""Integration tests: the Postgres repositories against a REAL Postgres database.

They need INTEGRATION_DATABASE_URL pointing at a throwaway database that already has the
migrations applied. CI provides one (a Postgres service container); locally they are skipped,
because your only database is your real Neon one.

Each test gets its own fresh user (unique email) and deletes it afterwards, which cascades to
that user's accounts and transactions, so tests never see each other's data.
"""

import os
import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import delete, pool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app import models as orm
from app.repositories.users import SqlUserRepository

INTEGRATION_URL = os.environ.get("INTEGRATION_DATABASE_URL")


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    if not INTEGRATION_URL:
        pytest.skip("INTEGRATION_DATABASE_URL not set (runs in CI)")
    # NullPool: no connections kept between tests (each test has its own event loop).
    engine = create_async_engine(INTEGRATION_URL, poolclass=pool.NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db_session:
        yield db_session
    await engine.dispose()


async def _new_user(session: AsyncSession) -> AsyncIterator[int]:
    user = await SqlUserRepository(session).add(f"{uuid.uuid4().hex}@test.local", "hash")
    yield user.id
    await session.rollback()  # clear any failed transaction a test left behind
    await session.execute(delete(orm.User).where(orm.User.id == user.id))
    await session.commit()


@pytest.fixture
async def user_id(session: AsyncSession) -> AsyncIterator[int]:
    async for value in _new_user(session):
        yield value


@pytest.fixture
async def other_user_id(session: AsyncSession) -> AsyncIterator[int]:
    async for value in _new_user(session):
        yield value
