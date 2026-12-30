"""Endpoints for administrators: accounts and the audit log."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.v1.dependencies import document_errors
from app.api.v1.security import AuditReader, UserManager
from app.core.audit_actions import AuditAction
from app.db.session import SessionDependency
from app.schemas.accounts import (
    AuditEventListResponse,
    AuditEventResponse,
    ChangeUserRequest,
    CreateUserRequest,
    RevokedSessionsResponse,
    TemporaryPasswordResponse,
    UserListResponse,
    Username,
    UserResponse,
)
from app.services import audit
from app.services import users as service

router = APIRouter(tags=["administration"])


@router.get("/users", responses=document_errors(401, 403, 422, 503))
def list_users(
    session: SessionDependency,
    _account: UserManager,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> UserListResponse:
    users, total = service.list_users(session, limit, offset)
    return UserListResponse(
        items=[UserResponse.of(user) for user in users], total=total, limit=limit, offset=offset
    )


@router.post("/users", status_code=201, responses=document_errors(401, 403, 409, 422, 503))
def create_user(
    session: SessionDependency, account: UserManager, request: CreateUserRequest
) -> TemporaryPasswordResponse:
    """Create an account with a temporary password, which is shown only in this answer."""
    user, password = service.create_user(
        session, account.actor, request.username, request.full_name, request.roles
    )
    return TemporaryPasswordResponse(user=UserResponse.of(user), temporary_password=password)


@router.patch("/users/{user_id}", responses=document_errors(401, 403, 404, 409, 422, 503))
def change_user(
    user_id: UUID, session: SessionDependency, account: UserManager, request: ChangeUserRequest
) -> UserResponse:
    """Change the name, roles or activity. New roles and deactivation log the person out."""
    user = service.change_user(
        session, account.actor, user_id, request.full_name, request.roles, request.is_active
    )
    return UserResponse.of(user)


@router.post("/users/{user_id}/password-reset", responses=document_errors(401, 403, 404, 422, 503))
def reset_password(
    user_id: UUID, session: SessionDependency, account: UserManager
) -> TemporaryPasswordResponse:
    """Replace a lost password with a temporary one and log the person out."""
    user, password = service.reset_password(session, account.actor, user_id)
    return TemporaryPasswordResponse(user=UserResponse.of(user), temporary_password=password)


@router.post(
    "/users/{user_id}/session-revocation", responses=document_errors(401, 403, 404, 422, 503)
)
def revoke_sessions(
    user_id: UUID, session: SessionDependency, account: UserManager
) -> RevokedSessionsResponse:
    """Log a person out everywhere, for example after a computer was lost."""
    return RevokedSessionsResponse(revoked=service.revoke_sessions(session, account.actor, user_id))


@router.get("/audit-events", responses=document_errors(401, 403, 422, 503))
def list_audit_events(
    session: SessionDependency,
    _account: AuditReader,
    action: AuditAction | None = None,
    username: Username | None = None,
    before: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AuditEventListResponse:
    """Return the audit log, newest first."""
    events, next_before = audit.list_events(session, action, username, before, limit)
    return AuditEventListResponse(
        items=[AuditEventResponse.model_validate(event) for event in events],
        next_before=next_before,
    )
