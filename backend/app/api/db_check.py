"""Readiness check: proves the API can reach Neon and run a query."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.db_check import DbCheckResponse
from app.services.db_status import get_db_status

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/db-check", response_model=DbCheckResponse)
async def db_check(session: Annotated[AsyncSession, Depends(get_session)]) -> DbCheckResponse:
    try:
        db_status = await get_db_status(session)
    except (SQLAlchemyError, OSError) as exc:
        # Log only the error type: the full message can contain the host name or user name.
        logger.warning("Database check failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unreachable",
        ) from exc

    return DbCheckResponse(
        status="ok",
        server_time=db_status.server_time,
        postgres_version=db_status.postgres_version,
        pgvector_enabled=db_status.pgvector_enabled,
    )
