"""Who may do what. This table is the only place that connects roles with permissions."""

from enum import StrEnum


class Role(StrEnum):
    INSPECTOR = "inspector"
    QUALITY_REVIEWER = "quality_reviewer"
    QUALITY_MANAGER = "quality_manager"
    ADMINISTRATOR = "administrator"


class Permission(StrEnum):
    INSPECTION_READ = "inspection:read"
    INSPECTION_CREATE = "inspection:create"
    ANALYSIS_START = "analysis:start"
    REVIEW_READ = "review:read"
    REVIEW_CREATE = "review:create"
    REPORT_CREATE = "report:create"
    USER_MANAGE = "user:manage"
    AUDIT_READ = "audit:read"


# A person can have several roles and then has the permissions of all of them.
# Administrators deliberately cannot see or decide inspections with this role alone.
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.INSPECTOR: frozenset(
        {
            Permission.INSPECTION_READ,
            Permission.INSPECTION_CREATE,
            Permission.ANALYSIS_START,
            # Inspectors must see what a reviewer wants to have measured again.
            Permission.REVIEW_READ,
        }
    ),
    Role.QUALITY_REVIEWER: frozenset(
        {
            Permission.INSPECTION_READ,
            Permission.ANALYSIS_START,
            Permission.REVIEW_READ,
            Permission.REVIEW_CREATE,
            Permission.REPORT_CREATE,
        }
    ),
    Role.QUALITY_MANAGER: frozenset(
        {Permission.INSPECTION_READ, Permission.REVIEW_READ, Permission.REPORT_CREATE}
    ),
    Role.ADMINISTRATOR: frozenset({Permission.USER_MANAGE, Permission.AUDIT_READ}),
}


def permissions_of(roles: frozenset[Role]) -> frozenset[Permission]:
    return frozenset(permission for role in roles for permission in ROLE_PERMISSIONS[role])
