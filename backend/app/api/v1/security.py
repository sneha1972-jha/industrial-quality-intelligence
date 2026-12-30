"""Decides who is behind a request and what the person may do."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request, Response

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.permissions import Permission
from app.db.session import SessionDependency
from app.services.accounts import Account, SessionLimits, find_account


def get_client_address(request: Request) -> str | None:
    return request.client.host if request.client else None


def get_session_limits(request: Request) -> SessionLimits:
    limits: SessionLimits = request.app.state.session_limits
    return limits


ClientAddress = Annotated[str | None, Depends(get_client_address)]
SessionLimitsDependency = Annotated[SessionLimits, Depends(get_session_limits)]


def get_account(
    request: Request,
    session: SessionDependency,
    limits: SessionLimitsDependency,
    ip_address: ClientAddress,
) -> Account:
    """Return the logged-in person, even if the password must still be changed."""
    settings: Settings = request.app.state.settings
    token = request.cookies.get(settings.session_cookie)
    account = find_account(session, token, limits, ip_address) if token else None
    if account is None:
        raise ApiError(401, "not_authenticated", "Log in to continue")
    return account


AnyAccount = Annotated[Account, Depends(get_account)]


def require(permission: Permission) -> Callable[[Account], Account]:
    def check(account: AnyAccount) -> Account:
        if account.must_change_password:
            raise ApiError(403, "password_change_required", "Change your temporary password first")
        if permission not in account.permissions:
            raise ApiError(403, "permission_denied", "Your account is not allowed to do this")
        return account

    return check


InspectionReader = Annotated[Account, Depends(require(Permission.INSPECTION_READ))]
InspectionCreator = Annotated[Account, Depends(require(Permission.INSPECTION_CREATE))]
AnalysisStarter = Annotated[Account, Depends(require(Permission.ANALYSIS_START))]
ReviewReader = Annotated[Account, Depends(require(Permission.REVIEW_READ))]
ReviewCreator = Annotated[Account, Depends(require(Permission.REVIEW_CREATE))]
ReportCreator = Annotated[Account, Depends(require(Permission.REPORT_CREATE))]
UserManager = Annotated[Account, Depends(require(Permission.USER_MANAGE))]
AuditReader = Annotated[Account, Depends(require(Permission.AUDIT_READ))]


def set_session_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        settings.session_cookie,
        token,
        max_age=settings.session_hours * 3600,
        path="/",
        httponly=True,  # scripts cannot read it
        samesite="strict",  # other websites cannot use it
        secure=settings.uses_https,
    )


def delete_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        settings.session_cookie,
        path="/",
        httponly=True,
        samesite="strict",
        secure=settings.uses_https,
    )
