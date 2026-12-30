"""Turns domain errors into HTTP responses, in one place.

Services raise business errors (NotFoundError, ...) without knowing about HTTP. Here each
error type gets its status code, so no route needs try/except for them.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.domain.errors import (
    AuthenticationError,
    ConflictError,
    DomainError,
    InvalidInputError,
    NotFoundError,
)

_STATUS_CODES: dict[type[DomainError], int] = {
    AuthenticationError: 401,
    NotFoundError: 404,
    ConflictError: 409,
    InvalidInputError: 422,
}


async def _handle_domain_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)  # noqa: S101 - registered only for DomainError
    status = next((code for kind, code in _STATUS_CODES.items() if isinstance(exc, kind)), 400)
    body: dict[str, str] = {"detail": exc.message}
    if isinstance(exc, InvalidInputError):
        body["field"] = exc.field  # lets the form show the message next to the right input
    return JSONResponse(status_code=status, content=body)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _handle_domain_error)
