"""Application-wide error handling.

Every error response has the same shape: a readable `detail` and a stable `code`
that the frontend can rely on.
"""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.schemas.errors import ErrorResponse, FieldError

logger = logging.getLogger(__name__)


class ApiError(HTTPException):
    """An expected problem, with a message that is safe to show to the client."""

    def __init__(
        self, status_code: int, code: str, detail: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code = code


def upload_too_large() -> ApiError:
    return ApiError(413, "upload_too_large", "The image must not be larger than 20 MB")


def error_response(status_code: int, code: str, detail: str) -> JSONResponse:
    body = ErrorResponse(detail=detail, code=code)
    return JSONResponse(status_code=status_code, content=body.model_dump(exclude_none=True))


async def handle_http_error(_request: Request, error: Exception) -> Response:
    assert isinstance(error, HTTPException)
    if error.status_code == 413:
        # Also covers FastAPI's own error when an upload passes the limit while arriving.
        error = upload_too_large()
    if isinstance(error, ApiError):
        code = error.code
    else:
        # Framework errors, such as an unknown address: 404 becomes "not_found".
        code = HTTPStatus(error.status_code).name.lower()
    response = error_response(error.status_code, code, error.detail)
    response.headers.update(error.headers or {})
    return response


async def handle_validation_error(_request: Request, error: Exception) -> Response:
    """Name the invalid fields without repeating the submitted values."""
    assert isinstance(error, RequestValidationError)
    body = ErrorResponse(
        detail="Some values are missing or invalid",
        code="validation_error",
        errors=[
            FieldError(field=".".join(str(part) for part in item["loc"][1:]), message=item["msg"])
            for item in error.errors()
        ],
    )
    return JSONResponse(status_code=422, content=body.model_dump())


async def handle_database_unavailable(_request: Request, error: Exception) -> Response:
    logger.error("The database is not available", exc_info=error)
    return error_response(503, "database_unavailable", "The database is not available")


async def handle_unexpected_errors(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    """Log unexpected errors and return a safe message without internal details."""
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Unexpected error during %s %r", request.method, request.url.path)
        return error_response(500, "internal_error", "Internal server error")


def register_error_handling(app: FastAPI) -> None:
    """Attach error handling. Call this before adding the CORS middleware.

    Unexpected errors use middleware because FastAPI runs a handler for `Exception`
    outside all middleware. Its response would have no CORS headers, so browsers
    would hide it.
    """
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(OperationalError, handle_database_unavailable)
    app.add_exception_handler(PoolTimeoutError, handle_database_unavailable)
    app.middleware("http")(handle_unexpected_errors)
