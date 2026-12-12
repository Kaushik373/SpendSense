"""FastAPI entry point.

`create_app()` is an application factory: it builds a fresh, fully wired app. Uvicorn uses the
module-level `app`; tests can call `create_app()` to get their own isolated instance.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(title=f"{settings.app_name} API", version=settings.app_version)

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
    return app


app = create_app()
