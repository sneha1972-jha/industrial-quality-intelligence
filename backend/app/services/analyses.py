"""Analyses the image of an inspection with the inference service.

`start_analysis` runs during the request. `AnalysisRunner` then does the slow part in the
background. The database decides who may work: every change locks the inspection first.
"""

import hashlib
import logging
from collections.abc import Callable
from concurrent.futures import Executor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.core.audit_actions import AuditAction
from app.core.errors import ApiError
from app.core.inspection_types import (
    AnalysisStatus,
    ImagingMethod,
    InspectionStatus,
    InspectionTarget,
    ModelKind,
    ReviewStatus,
)
from app.db.models import Analysis, Detection, Image, Inspection
from app.integrations.image_storage import LocalImageStorage
from app.integrations.inference import InferenceClient, InferenceError
from app.integrations.inference_contract import InferenceReply
from app.services.audit import SYSTEM, Actor, record
from app.services.inspections import get_inspection, lock_inspection

logger = logging.getLogger(__name__)

# Added to the timeout of the service. After that, the work must have been interrupted.
STALE_MARGIN = timedelta(seconds=60)


def is_supported(inspection: Inspection) -> bool:
    """The model only knows photographs of steel surfaces."""
    return (
        inspection.target is InspectionTarget.STEEL_SURFACE
        and inspection.imaging_method is ImagingMethod.VISUAL
    )


def latest_analysis(session: Session, inspection_id: UUID) -> Analysis | None:
    return session.scalars(_newest_first(inspection_id).limit(1)).first()


def list_analyses(session: Session, inspection_id: UUID) -> tuple[Inspection, list[Analysis]]:
    inspection = get_inspection(session, inspection_id)
    query = _newest_first(inspection_id).options(selectinload(Analysis.detections))
    return inspection, list(session.scalars(query))


def _newest_first(inspection_id: UUID) -> Select[Analysis]:
    return (
        select(Analysis)
        .where(Analysis.inspection_id == inspection_id)
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
    )


def find_obstacle(
    inspection: Inspection, latest: Analysis | None, stale_after: timedelta
) -> ApiError | None:
    """Return why no analysis can start now, or None."""
    if not is_supported(inspection):
        return ApiError(
            422,
            "unsupported_inspection_type",
            "The AI model only supports visual images of steel surfaces",
        )
    if len(inspection.images) != 1:
        return ApiError(409, "image_count_not_supported", "The inspection must have one image")
    if (
        latest is not None
        and latest.status is AnalysisStatus.RUNNING
        and datetime.now(UTC) - latest.started_at < stale_after
    ):
        return ApiError(409, "analysis_running", "The inspection is already being analysed")
    if (
        latest is not None
        and latest.status is AnalysisStatus.SUCCEEDED
        and latest.model_kind is ModelKind.MODEL
    ):
        return ApiError(409, "already_analysed", "The inspection was already analysed")
    return None


def start_analysis(
    session: Session,
    actor: Actor,
    inspection_id: UUID,
    replaces_analysis_id: UUID | None,
    stale_after: timedelta,
) -> Analysis:
    """Reserve the inspection for one new analysis. Simultaneous requests wait for the lock."""
    inspection = lock_inspection(session, inspection_id)
    latest = latest_analysis(session, inspection_id)
    obstacle = find_obstacle(inspection, latest, stale_after)
    if obstacle:
        raise obstacle

    if latest and latest.status is AnalysisStatus.SUCCEEDED and replaces_analysis_id != latest.id:
        # A repeated request names an older analysis and therefore ends here.
        raise ApiError(
            409, "already_analysed", "To replace the current test result, the request must name it"
        )
    if latest and latest.status is AnalysisStatus.RUNNING:
        logger.warning("Analysis %s was interrupted and is replaced", latest.id)
        _record_failure(inspection, latest, "interrupted")
        session.flush()  # the database allows only one running analysis per inspection

    now = datetime.now(UTC)
    analysis = Analysis(
        inspection_id=inspection.id,
        image_id=inspection.images[0].id,
        created_at=now,
        started_at=now,
    )
    session.add(analysis)
    inspection.status = InspectionStatus.PROCESSING
    # An earlier decision was about an earlier result. It stays in the history.
    inspection.review_status = ReviewStatus.NOT_REVIEWED
    session.flush()
    record(
        session,
        AuditAction.ANALYSIS_STARTED,
        actor,
        inspection.id,
        analysis_id=str(analysis.id),
    )
    session.commit()
    return analysis


def _record_failure(inspection: Inspection, analysis: Analysis, code: str) -> None:
    analysis.status = AnalysisStatus.FAILED
    analysis.error_code = code
    analysis.finished_at = datetime.now(UTC)
    inspection.status = InspectionStatus.FAILED


def _record_success(inspection: Inspection, analysis: Analysis, reply: InferenceReply) -> None:
    result = reply.result
    analysis.status = AnalysisStatus.SUCCEEDED
    analysis.finished_at = datetime.now(UTC)
    analysis.model_kind = reply.kind
    analysis.model_name = result.model.name
    analysis.model_version = result.model.version
    analysis.model_sha256 = result.model.sha256
    analysis.schema_version = result.schema_version
    analysis.confidence_threshold = result.confidence_threshold
    analysis.image_width = result.image.width
    analysis.image_height = result.image.height
    best_first = sorted(result.detections, key=lambda item: item.confidence, reverse=True)
    analysis.detections = [
        Detection(
            position=position,
            class_id=item.class_id,
            class_name=item.class_name,
            class_label=reply.class_labels[item.class_id],
            confidence=item.confidence,
            x1=item.box[0],
            y1=item.box[1],
            x2=item.box[2],
            y2=item.box[3],
        )
        for position, item in enumerate(best_first, start=1)
    ]
    inspection.status = InspectionStatus.COMPLETED


@dataclass(frozen=True)
class _Job:
    inspection_id: UUID
    path: Path
    media_type: str
    sha256: str
    stored_size: tuple[int, int]


class AnalysisRunner:
    """Does the slow part of an analysis outside the request."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        storage: LocalImageStorage,
        client: InferenceClient,
        executor: Executor,
        timeout_seconds: float,
    ) -> None:
        self._session_factory = session_factory
        self._storage = storage
        self._client = client
        self._executor = executor
        self.stale_after = timedelta(seconds=timeout_seconds) + STALE_MARGIN

    def submit(self, analysis_id: UUID) -> None:
        self._executor.submit(self.run, analysis_id)

    def run(self, analysis_id: UUID) -> None:
        """Analyse and record the outcome. Never raises, because nobody would see it."""
        try:
            job = self._begin(analysis_id)
            if job is None:
                return
            try:
                reply = self._analyse(job)
            except InferenceError as error:
                logger.warning("Analysis %s failed: %s", analysis_id, error.code)
                code = error.code
                self._finish(job, analysis_id, lambda i, a: _record_failure(i, a, code))
            except Exception:
                logger.exception("Analysis %s failed unexpectedly", analysis_id)
                self._finish(job, analysis_id, lambda i, a: _record_failure(i, a, "internal_error"))
            else:
                self._finish(job, analysis_id, lambda i, a: _record_success(i, a, reply))
        except Exception:
            # For example the database stopped. The analysis can be started again when it is stale.
            logger.exception("The outcome of analysis %s could not be recorded", analysis_id)

    def _begin(self, analysis_id: UUID) -> _Job | None:
        with self._session_factory.begin() as session:
            analysis = session.get(Analysis, analysis_id, with_for_update=True)
            if analysis is None or analysis.status is not AnalysisStatus.RUNNING:
                logger.warning("Analysis %s is no longer needed", analysis_id)
                return None
            analysis.started_at = datetime.now(UTC)
            image = session.get_one(Image, analysis.image_id)
            return _Job(
                inspection_id=analysis.inspection_id,
                path=self._storage.path_for(image.storage_key),
                media_type=image.media_type,
                sha256=image.sha256,
                stored_size=(image.width, image.height),
            )

    def _analyse(self, job: _Job) -> InferenceReply:
        try:
            content = job.path.read_bytes()
        except OSError as error:
            logger.exception("An image file cannot be read")
            raise InferenceError("image_file_missing") from error
        if hashlib.sha256(content).hexdigest() != job.sha256:
            raise InferenceError("image_file_changed")

        reply = self._client.analyse(content, job.media_type)
        # Boxes refer to the upright image. For a turned phone photo, the stored sides are swapped.
        size = (reply.result.image.width, reply.result.image.height)
        if size not in (job.stored_size, job.stored_size[::-1]):
            logger.error("The result belongs to an image of another size")
            raise InferenceError("invalid_result")
        return reply

    def _finish(
        self, job: _Job, analysis_id: UUID, save: Callable[[Inspection, Analysis], None]
    ) -> None:
        """Save the outcome in one step, unless another analysis has replaced this one."""
        with self._session_factory.begin() as session:
            inspection = lock_inspection(session, job.inspection_id)
            analysis = session.get_one(Analysis, analysis_id)
            if analysis.status is not AnalysisStatus.RUNNING:
                logger.warning("The late result of analysis %s was ignored", analysis_id)
                return
            save(inspection, analysis)
            record(
                session,
                AuditAction.ANALYSIS_FINISHED,
                SYSTEM,
                inspection.id,
                analysis_id=str(analysis.id),
                status=analysis.status.value,
                error_code=analysis.error_code,
                model_name=analysis.model_name,
                model_version=analysis.model_version,
                model_sha256=analysis.model_sha256,
            )
