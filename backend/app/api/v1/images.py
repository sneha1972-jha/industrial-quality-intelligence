"""Endpoint for downloading original images."""

import logging
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.api.v1.dependencies import StorageDependency, document_errors
from app.core.errors import ApiError
from app.db.session import SessionDependency
from app.services import inspections as service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/images", tags=["images"])


@router.get(
    "/{image_id}/content",
    response_class=FileResponse,
    responses=document_errors(404, 422, 500, 503),
)
def get_image_content(
    image_id: UUID, session: SessionDependency, storage: StorageDependency
) -> FileResponse:
    """Return the original image, byte for byte."""
    image = service.get_image(session, image_id)
    path = storage.path_for(image.storage_key)
    if not path.is_file():
        logger.error("The file of image %s is missing", image_id)
        raise ApiError(500, "image_file_missing", "The stored image file is missing")
    return FileResponse(
        path,
        media_type=image.media_type,
        filename=image.original_filename,
        content_disposition_type="inline",
        headers={
            # The browser must trust our media type instead of guessing from the content.
            "X-Content-Type-Options": "nosniff",
            # Other websites must not embed inspection images.
            "Cross-Origin-Resource-Policy": "same-site",
        },
    )
