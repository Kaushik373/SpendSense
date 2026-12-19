"""Database connection layer: builds the engine (connection pool) and the session factory.

Design: plain SQLAlchemy only, no FastAPI imports. FastAPI-specific wiring lives in `app/api/deps.py`,
so this module can be reused by Alembic, scripts and tests. Nothing is created at import time; `main.py`
builds the engine on startup and disposes of it on shutdown (no hidden global state).
"""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine


def build_engine(database_url: str) -> AsyncEngine:
    """Create the async engine: a pool of reusable connections to Postgres.

    Opening a new connection to Neon (over the internet, with TLS) is slow, so we keep a few open
    and reuse them. The engine is lazy: no connection is made until the first query.
    """
    return create_async_engine(
        database_url,
        pool_size=5,  # keep at most 5 connections open (plenty for one user; Neon free tier is small)
        max_overflow=0,  # never open extra connections beyond pool_size
        pool_pre_ping=True,  # test a connection before using it; Neon closes idle ones when it sleeps
        pool_recycle=300,  # replace connections older than 5 minutes
    )


def build_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create a factory that hands out a new session (one unit of DB work) each time it is called."""
    return async_sessionmaker(
        engine,
        expire_on_commit=False,  # keep loaded objects usable after commit (needed with async)
    )
