"""Creates and finds inspections."""

import logging
import unicodedata
from dataclasses import dataclass
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.audit_actions import AuditAction
from app.core.errors import ApiError
from app.core.inspection_types import (
    ImagingMethod,
    InspectionStage,
    InspectionStatus,
    InspectionTarget,
    ReviewStatus,
)
from app.db.models import Image, Inspection
from app.integrations.image_storage import LocalImageStorage
from app.services.audit import Actor, record
from app.services.image_validation import inspect_image

logger = logging.getLogger(__name__)

MAX_FILENAME_LENGTH = 255


@dataclass(frozen=True)
class InspectionDetails:
    target: InspectionTarget
    imaging_method: ImagingMethod
    stage: InspectionStage
    batch_reference: str | None


@dataclass(frozen=True)
class InspectionFilters:
    """Conditions for the inspection list. None means "any value"."""

    target: InspectionTarget | None = None
    imaging_method: ImagingMethod | None = None
    stage: InspectionStage | None = None
    status: InspectionStatus | None = None
    review_status: ReviewStatus | None = None
    batch_reference: str | None = None

    def conditions(self) -> list[ColumnElement[bool]]:
        wanted = [
            (Inspection.target, self.target),
            (Inspection.imaging_method, self.imaging_method),
            (Inspection.stage, self.stage),
            (Inspection.status, self.status),
            (Inspection.review_status, self.review_status),
            (Inspection.batch_reference, self.batch_reference),
        ]
        return [column == value for column, value in wanted if value is not None]


def clean_filename(filename: str | None) -> str:
    """Make a filename safe to display. It is never used as a storage path."""
    name = (filename or "").replace("\\", "/").rsplit("/", maxsplit=1)[-1]
    # Unicode categories starting with "C" are control and other invisible characters.
    visible = "".join(char for char in name if unicodedata.category(char)[0] != "C").strip()
    return visible[:MAX_FILENAME_LENGTH] or "image"


def create_inspection(
    session: Session,
    storage: LocalImageStorage,
    actor: Actor,
    details: InspectionDetails,
    file: BinaryIO,
    filename: str | None,
) -> Inspection:
    """Validate and store an image, then record it with a new pending inspection."""
    facts = inspect_image(file)
    image_id = uuid4()
    storage_key = _save_file(storage, file, image_id, facts.extension)

    inspection = Inspection(
        target=details.target,
        imaging_method=details.imaging_method,
        stage=details.stage,
        batch_reference=details.batch_reference,
        status=InspectionStatus.PENDING,
        created_by_id=actor.user_id,
        images=[
            Image(
                id=image_id,
                storage_key=storage_key,
                original_filename=clean_filename(filename),
                media_type=facts.media_type,
                byte_size=facts.byte_size,
                width=facts.width,
                height=facts.height,
                sha256=facts.sha256,
            )
        ],
    )
    try:
        session.add(inspection)
        session.flush()
        record(session, AuditAction.INSPECTION_CREATED, actor, inspection.id)
        record(
            session,
            AuditAction.IMAGE_UPLOADED,
            actor,
            inspection.id,
            image_id=str(image_id),
            sha256=facts.sha256,
        )
        session.flush()  # sends the rows, but nothing is permanent yet
    except Exception:
        storage.delete(storage_key)
        raise

    try:
        session.commit()
    except Exception:
        # If the connection broke here, the commit may still have succeeded. An unused
        # file is harmless, but a record without its image is not, so keep the file.
        logger.error("Could not confirm that image %s was recorded; its file was kept", image_id)
        raise
    return inspection


def _save_file(storage: LocalImageStorage, file: BinaryIO, image_id: UUID, extension: str) -> str:
    try:
        return storage.save(file, image_id, extension)
    except OSError as error:
        logger.exception("Could not store image %s", image_id)
        raise ApiError(503, "storage_unavailable", "The image could not be stored") from error


def list_inspections(
    session: Session, filters: InspectionFilters, limit: int, offset: int
) -> tuple[list[Inspection], int]:
    """Return one page, newest first, and the total number of matches."""
    conditions = filters.conditions()
    total = session.scalar(select(func.count()).select_from(Inspection).where(*conditions)) or 0
    page = session.scalars(
        select(Inspection)
        .where(*conditions)
        .options(selectinload(Inspection.images))
        # The id gives inspections with the same time a fixed order between pages.
        .order_by(Inspection.created_at.desc(), Inspection.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(page), total


def get_inspection(session: Session, inspection_id: UUID) -> Inspection:
    inspection = session.get(Inspection, inspection_id)
    if inspection is None:
        raise inspection_not_found()
    return inspection


def lock_inspection(session: Session, inspection_id: UUID) -> Inspection:
    """Read an inspection and make other changes to it wait until this one is committed."""
    inspection = session.get(
        Inspection, inspection_id, with_for_update=True, populate_existing=True
    )
    if inspection is None:
        raise inspection_not_found()
    return inspection


def inspection_not_found() -> ApiError:
    return ApiError(404, "inspection_not_found", "The inspection does not exist")


def get_image(session: Session, image_id: UUID) -> Image:
    image = session.get(Image, image_id)
    if image is None:
        raise ApiError(404, "image_not_found", "The image does not exist")
    return image
