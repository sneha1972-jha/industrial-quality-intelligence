"""Shared pieces of the version 1 endpoints."""

from typing import Annotated, Any

from fastapi import Depends, Request

from app.integrations.image_storage import LocalImageStorage
from app.schemas.errors import ErrorResponse


def get_storage(request: Request) -> LocalImageStorage:
    storage: LocalImageStorage = request.app.state.image_storage
    return storage


StorageDependency = Annotated[LocalImageStorage, Depends(get_storage)]


def document_errors(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    """Describe error responses in the interactive API documentation."""
    return {status_code: {"model": ErrorResponse} for status_code in status_codes}
