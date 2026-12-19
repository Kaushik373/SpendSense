"""Reads basic facts from the database, to prove the connection works end to end."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class DbStatus:
    """Plain result of the check. Independent of the API's response shape (see schemas/db_check.py)."""

    server_time: datetime
    postgres_version: str
    pgvector_enabled: bool


_STATUS_SQL = text(
    """
    SELECT
        now()                                                   AS server_time,
        current_setting('server_version')                       AS postgres_version,
        EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector') AS pgvector_enabled
    """
)


async def get_db_status(session: AsyncSession) -> DbStatus:
    result = await session.execute(_STATUS_SQL)
    row = result.one()
    return DbStatus(
        server_time=row.server_time,
        postgres_version=row.postgres_version,
        pgvector_enabled=row.pgvector_enabled,
    )
