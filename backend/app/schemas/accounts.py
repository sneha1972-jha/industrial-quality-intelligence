"""Request and response models for login, accounts and the audit log."""

from datetime import datetime
from typing import Annotated, Any, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
)

from app.core.audit_actions import AuditAction
from app.core.permissions import Permission, Role
from app.db.models import User
from app.schemas.inspections import reject_control_characters
from app.services.accounts import Account

# The rules for new passwords are in app/core/passwords.py. This only limits the work.
PasswordInput = Annotated[SecretStr, Field(min_length=1, max_length=1000)]


def clean_username(value: object) -> object:
    """Capital letters and surrounding spaces make no difference. The login does the same."""
    return value.strip().lower() if isinstance(value, str) else value


Username = Annotated[
    str,
    BeforeValidator(clean_username),
    StringConstraints(pattern=r"^[a-z0-9][a-z0-9._-]{2,49}$"),
]
FullName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(reject_control_characters),
]
Roles = Annotated[frozenset[Role], Field(min_length=1)]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(Request):
    username: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    password: PasswordInput


class PasswordChangeRequest(Request):
    current_password: PasswordInput
    new_password: PasswordInput


class AccountResponse(BaseModel):
    """The logged-in person. The frontend uses the permissions only to hide what is refused."""

    username: str
    full_name: str
    roles: list[Role]
    permissions: list[Permission]
    must_change_password: bool

    @classmethod
    def of(cls, account: Account) -> Self:
        return cls(
            username=account.username,
            full_name=account.full_name,
            roles=sorted(account.roles),
            permissions=sorted(account.permissions),
            must_change_password=account.must_change_password,
        )


class CreateUserRequest(Request):
    username: Username
    full_name: FullName
    roles: Roles


class ChangeUserRequest(Request):
    """Missing values stay unchanged."""

    full_name: FullName | None = None
    roles: Roles | None = None
    is_active: bool | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    full_name: str
    roles: list[Role]
    is_active: bool
    # Set while the person has not replaced the temporary password.
    temporary_password_expires_at: datetime | None
    created_at: datetime

    @classmethod
    def of(cls, user: User) -> Self:
        return cls(
            id=user.id,
            username=user.username,
            full_name=user.full_name,
            roles=sorted(user.roles),
            is_active=user.is_active,
            temporary_password_expires_at=user.temporary_password_expires_at,
            created_at=user.created_at,
        )


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int
    limit: int
    offset: int


class TemporaryPasswordResponse(BaseModel):
    user: UserResponse
    # Shown only once. The database stores nothing but its hash.
    temporary_password: str


class RevokedSessionsResponse(BaseModel):
    revoked: int


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    action: AuditAction
    # Null for the system, the command line and logins with an unknown name
    actor_username: str | None
    subject_id: UUID | None
    ip_address: str | None
    details: dict[str, Any]


class AuditEventListResponse(BaseModel):
    # Newest first
    items: list[AuditEventResponse]
    # Send it as "before" to get the next page. Null on the last page.
    next_before: int | None
