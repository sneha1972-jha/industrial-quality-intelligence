"""The events that the audit log can contain."""

from enum import StrEnum


class AuditAction(StrEnum):
    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    PASSWORD_CHANGED = "password_changed"
    INSPECTION_CREATED = "inspection_created"
    IMAGE_UPLOADED = "image_uploaded"
    ANALYSIS_STARTED = "analysis_started"
    ANALYSIS_FINISHED = "analysis_finished"
    REVIEW_SUBMITTED = "review_submitted"
    REVIEW_HISTORY_VIEWED = "review_history_viewed"
    REPORT_GENERATED = "report_generated"
    REPORT_EXPORTED = "report_exported"
    USER_CREATED = "user_created"
    USER_CHANGED = "user_changed"
    PASSWORD_RESET = "password_reset"
    SESSIONS_REVOKED = "sessions_revoked"
