"""Checks that run before a request reaches any endpoint."""

from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from starlette.middleware.base import RequestResponseEndpoint

from app.core.config import LOCAL_HOSTS
from app.core.errors import error_response, upload_too_large

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
# A request also contains the other form fields and separators, so it may be slightly larger.
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + 64 * 1024

READ_ONLY_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def is_local_host(host_header: str) -> bool:
    try:
        return urlsplit(f"//{host_header}").hostname in LOCAL_HOSTS
    except ValueError:
        return False


def is_too_large(content_length: str | None) -> bool:
    return content_length is not None and (
        not content_length.isdecimal() or int(content_length) > MAX_REQUEST_BYTES
    )


# The only addresses below /api that work without a session.
PUBLIC_API_PATHS = frozenset({"/api/v1/auth/login"})

SECURITY_HEADERS = {
    # Browsers must trust our media types instead of guessing from the content.
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    # Other websites must not embed answers, such as inspection images.
    "Cross-Origin-Resource-Policy": "same-site",
}
# Answers contain data and never a page. The documentation pages need their own scripts.
CONTENT_POLICY = "default-src 'none'; frame-ancestors 'none'"
DOCUMENTATION_PATHS = frozenset({"/docs", "/redoc", "/docs/oauth2-redirect"})


def register_security_headers(app: FastAPI, uses_https: bool) -> None:
    @app.middleware("http")
    async def add_headers(request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if request.url.path not in DOCUMENTATION_PATHS:
            response.headers["Content-Security-Policy"] = CONTENT_POLICY
        if request.url.path.startswith("/api/"):
            # Nothing may stay in the cache of a shared computer after the logout.
            response.headers["Cache-Control"] = "no-store"
        if uses_https:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response


def register_request_checks(app: FastAPI, allowed_origins: list[str], session_cookie: str) -> None:
    @app.middleware("http")
    async def check_request(request: Request, call_next: RequestResponseEndpoint) -> Response:
        # A hostile website can point its own domain name at this computer to get
        # around browser protections. Its requests still carry that domain name here.
        host = request.headers.get("host", "")
        if not is_local_host(host):
            return error_response(400, "host_not_allowed", "This host name is not allowed")

        # CORS stops other websites from reading responses, but not from sending forms.
        # Tools such as curl send no Origin. The API's own /docs page has the same origin.
        origin = request.headers.get("origin")
        own_origin = f"{request.url.scheme}://{host}"
        if (
            request.method not in READ_ONLY_METHODS
            and origin is not None
            and origin != own_origin
            and origin not in allowed_origins
        ):
            return error_response(403, "origin_not_allowed", "This website is not allowed")

        has_session = session_cookie in request.cookies
        if request.method not in READ_ONLY_METHODS and has_session and origin is None:
            # Browsers always send it, so its absence cannot hide a request from another website.
            return error_response(403, "origin_required", "The request must name its origin")

        # Every new endpoint is private, even if somebody forgets to protect it. This also
        # stops uploads of strangers before they arrive. The endpoints check the session itself.
        path = request.url.path
        if (
            path.startswith("/api/")
            and path not in PUBLIC_API_PATHS
            and request.method != "OPTIONS"
            and not has_session
        ):
            return error_response(401, "not_authenticated", "Log in to continue")

        # Refuse an upload that announces it is too large before receiving any of it.
        # Uploads that do not announce their size are counted while they arrive.
        if is_too_large(request.headers.get("content-length")):
            too_large = upload_too_large()
            return error_response(too_large.status_code, too_large.code, too_large.detail)

        return await call_next(request)
