"""Application-wide error handling."""

import logging

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint

logger = logging.getLogger(__name__)


async def handle_unexpected_errors(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    """Log unexpected errors and return a safe message without internal details."""
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Unexpected error during %s %r", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


def register_error_handling(app: FastAPI) -> None:
    """Attach error handling. Call this before adding the CORS middleware.

    This is middleware because FastAPI runs a handler for `Exception` outside all
    middleware. Its response would have no CORS headers, so browsers would hide it.
    """
    app.middleware("http")(handle_unexpected_errors)
