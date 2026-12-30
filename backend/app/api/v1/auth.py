"""Endpoints for login, logout and the own password."""

from fastapi import APIRouter, Request, Response

from app.api.v1.dependencies import document_errors
from app.api.v1.security import (
    AnyAccount,
    ClientAddress,
    SessionLimitsDependency,
    delete_session_cookie,
    set_session_cookie,
)
from app.db.session import SessionDependency
from app.schemas.accounts import AccountResponse, LoginRequest, PasswordChangeRequest
from app.services import accounts as service

router = APIRouter(prefix="/auth", tags=["login"])


@router.post("/login", responses=document_errors(401, 403, 422, 429, 503))
def log_in(
    request: Request,
    response: Response,
    session: SessionDependency,
    limits: SessionLimitsDependency,
    ip_address: ClientAddress,
    credentials: LoginRequest,
) -> AccountResponse:
    """Check the password and set the session cookie."""
    account, token = service.log_in(
        session, credentials.username, credentials.password.get_secret_value(), limits, ip_address
    )
    set_session_cookie(response, request.app.state.settings, token)
    return AccountResponse.of(account)


@router.post("/logout", status_code=204, responses=document_errors(401, 403, 503))
def log_out(request: Request, session: SessionDependency, account: AnyAccount) -> Response:
    """End this session. The token is worthless afterwards, even if somebody copied it."""
    service.log_out(session, account)
    response = Response(status_code=204)
    delete_session_cookie(response, request.app.state.settings)
    return response


@router.get("/me", responses=document_errors(401, 503))
def get_own_account(account: AnyAccount) -> AccountResponse:
    return AccountResponse.of(account)


@router.post("/password", responses=document_errors(401, 403, 409, 422, 429, 503))
def change_own_password(
    request: Request,
    response: Response,
    session: SessionDependency,
    limits: SessionLimitsDependency,
    account: AnyAccount,
    passwords: PasswordChangeRequest,
) -> AccountResponse:
    """Replace the password. All other sessions of the person end."""
    changed, token = service.change_password(
        session,
        account,
        passwords.current_password.get_secret_value(),
        passwords.new_password.get_secret_value(),
        limits,
    )
    set_session_cookie(response, request.app.state.settings, token)
    return AccountResponse.of(changed)
