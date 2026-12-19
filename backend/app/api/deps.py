"""Shared FastAPI dependencies, injected into routes with `Depends(...)`."""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Give the route one database session for this request, and always close it afterwards.

    The session factory was created on startup and stored on `app.state` (see `main.py`).
    """
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session  # the route runs here; when it finishes (or crashes), the session is closed
