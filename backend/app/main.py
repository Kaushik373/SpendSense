"""FastAPI entry point.

`create_app()` is an application factory: it builds a fresh, fully wired app. Uvicorn uses the
module-level `app`; tests can call `create_app()` to get their own isolated instance.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import db_check, health
from app.config import Settings, get_settings
from app.db import build_engine, build_session_factory


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # --- startup: runs once, before the first request ---
        engine = build_engine(settings.database_url.get_secret_value())
        app.state.session_factory = build_session_factory(engine)
        yield  # the server handles requests while we are paused here
        # --- shutdown: runs once, when the server stops ---
        await engine.dispose()  # close every pooled connection to Neon cleanly

    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        lifespan=lifespan,
    )

    # CORS: the browser blocks a page on localhost:3000 from calling an API on localhost:8000
    # unless the API explicitly allows that origin.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,  # needed later for the login cookie
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(db_check.router)
    return app


app = create_app()
