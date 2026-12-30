"""Database tables."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.core.inspection_types import (
    AnalysisStatus,
    FindingVerdict,
    ImagingMethod,
    InspectionStage,
    InspectionStatus,
    InspectionTarget,
    ModelKind,
    ReviewDecision,
    ReviewStatus,
)


class Base(DeclarativeBase):
    # Predictable constraint names, so that later migrations can refer to them.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {datetime: DateTime(timezone=True)}


def text_enum(enum_class: type[StrEnum], constraint_name: str) -> Enum:
    """Store an enum as text with a CHECK constraint.

    Adding a value then needs only a simple migration, unlike a PostgreSQL enum type.
    """
    return Enum(
        enum_class,
        name=constraint_name,
        native_enum=False,
        create_constraint=True,
        length=30,
        values_callable=lambda members: [member.value for member in members],
    )


class Inspection(Base):
    __tablename__ = "inspections"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    target: Mapped[InspectionTarget] = mapped_column(text_enum(InspectionTarget, "target"))
    imaging_method: Mapped[ImagingMethod] = mapped_column(
        text_enum(ImagingMethod, "imaging_method")
    )
    stage: Mapped[InspectionStage] = mapped_column(text_enum(InspectionStage, "stage"))
    batch_reference: Mapped[str | None] = mapped_column(String(100), index=True)
    status: Mapped[InspectionStatus] = mapped_column(
        text_enum(InspectionStatus, "status"), default=InspectionStatus.PENDING
    )
    # A copy of the newest decision, so that lists can be filtered by it.
    review_status: Mapped[ReviewStatus] = mapped_column(
        text_enum(ReviewStatus, "review_status"),
        default=ReviewStatus.NOT_REVIEWED,
        server_default=ReviewStatus.NOT_REVIEWED.value,
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    # "all" leaves deletion to the database, which refuses to delete an inspection with images.
    images: Mapped[list["Image"]] = relationship(
        back_populates="inspection",
        order_by="(Image.created_at, Image.id)",
        passive_deletes="all",
    )

    # Matches the order of the inspection list.
    __table_args__ = (Index("ix_inspections_created_at_id", "created_at", "id"),)


class Image(Base):
    """Facts about a stored image. The image itself is a file outside the database."""

    __tablename__ = "images"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    inspection_id: Mapped[UUID] = mapped_column(
        ForeignKey("inspections.id", ondelete="RESTRICT"), index=True
    )
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    media_type: Mapped[str] = mapped_column(String(50))
    byte_size: Mapped[int]
    width: Mapped[int]
    height: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    inspection: Mapped[Inspection] = relationship(back_populates="images")

    __table_args__ = (
        CheckConstraint("media_type IN ('image/jpeg', 'image/png')", name="media_type"),
        CheckConstraint("byte_size > 0", name="byte_size"),
        CheckConstraint("width > 0 AND height > 0", name="dimensions"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256"),
    )


class Analysis(Base):
    """One attempt to find defects in an image, with the exact model that did it.

    A new attempt creates a new row. Old results are never changed.
    """

    __tablename__ = "analyses"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    inspection_id: Mapped[UUID] = mapped_column(
        ForeignKey("inspections.id", ondelete="RESTRICT"), index=True
    )
    image_id: Mapped[UUID] = mapped_column(ForeignKey("images.id", ondelete="RESTRICT"))
    status: Mapped[AnalysisStatus] = mapped_column(
        text_enum(AnalysisStatus, "status"), default=AnalysisStatus.RUNNING
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Set again when the work really begins, because an analysis may have to wait for others.
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None]

    # Only after a failure
    error_code: Mapped[str | None] = mapped_column(String(50))

    # Only after a success. All values come from the inference service.
    model_kind: Mapped[ModelKind | None] = mapped_column(text_enum(ModelKind, "model_kind"))
    model_name: Mapped[str | None] = mapped_column(String(200))
    model_version: Mapped[str | None] = mapped_column(String(100))
    model_sha256: Mapped[str | None] = mapped_column(String(64))
    schema_version: Mapped[str | None] = mapped_column(String(20))
    confidence_threshold: Mapped[float | None]
    # The size of the upright image, which the boxes refer to.
    image_width: Mapped[int | None]
    image_height: Mapped[int | None]

    detections: Mapped[list["Detection"]] = relationship(
        order_by="Detection.position", passive_deletes="all"
    )

    __table_args__ = (
        CheckConstraint(
            "status <> 'running' OR (finished_at IS NULL AND error_code IS NULL)", name="running"
        ),
        CheckConstraint(
            "status <> 'failed' OR (finished_at IS NOT NULL AND error_code IS NOT NULL)",
            name="failed",
        ),
        # A result without its model could never be explained later.
        CheckConstraint(
            "status <> 'succeeded' OR (finished_at IS NOT NULL AND error_code IS NULL "
            "AND model_kind IS NOT NULL AND model_name IS NOT NULL "
            "AND model_version IS NOT NULL AND model_sha256 IS NOT NULL "
            "AND schema_version IS NOT NULL AND confidence_threshold IS NOT NULL "
            "AND image_width IS NOT NULL AND image_height IS NOT NULL)",
            name="succeeded",
        ),
        CheckConstraint("model_sha256 ~ '^[0-9a-f]{64}$'", name="model_sha256"),
        CheckConstraint("confidence_threshold BETWEEN 0 AND 1", name="confidence_threshold"),
        CheckConstraint("image_width > 0 AND image_height > 0", name="image_size"),
        # The last protection against analysing the same inspection twice at the same time.
        Index(
            "uq_analyses_running",
            "inspection_id",
            unique=True,
            postgresql_where=text("status = 'running'"),
        ),
    )


class Detection(Base):
    """One possible defect. The box is in pixels of the upright original image."""

    __tablename__ = "detections"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    analysis_id: Mapped[UUID] = mapped_column(ForeignKey("analyses.id", ondelete="RESTRICT"))
    # 1 is the detection with the highest confidence.
    position: Mapped[int]
    class_id: Mapped[int]
    class_name: Mapped[str] = mapped_column(String(100))
    class_label: Mapped[str] = mapped_column(String(100))
    confidence: Mapped[float]
    x1: Mapped[float]
    y1: Mapped[float]
    x2: Mapped[float]
    y2: Mapped[float]

    __table_args__ = (
        UniqueConstraint("analysis_id", "position"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence"),
        CheckConstraint("x1 >= 0 AND y1 >= 0 AND x1 < x2 AND y1 < y2", name="box"),
    )


class Review(Base):
    """One decision of a person. Reviews are only added, so together they are the history."""

    __tablename__ = "reviews"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    # Chosen by the client, so that a repeated request does not add a second review.
    request_id: Mapped[UUID] = mapped_column(unique=True)
    inspection_id: Mapped[UUID] = mapped_column(
        ForeignKey("inspections.id", ondelete="RESTRICT"), index=True
    )
    # The result that the person saw. Empty if there was none, for example for a weld.
    analysis_id: Mapped[UUID | None] = mapped_column(ForeignKey("analyses.id", ondelete="RESTRICT"))
    # A name typed by the person. It is not verified, because there is no login yet.
    reviewer: Mapped[str] = mapped_column(String(100))
    decision: Mapped[ReviewDecision] = mapped_column(text_enum(ReviewDecision, "decision"))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    findings: Mapped[list["ReviewFinding"]] = relationship(passive_deletes="all")

    __table_args__ = (CheckConstraint("char_length(notes) <= 2000", name="notes"),)


class ReviewFinding(Base):
    """What the person said about one detection."""

    __tablename__ = "review_findings"

    review_id: Mapped[UUID] = mapped_column(
        ForeignKey("reviews.id", ondelete="RESTRICT"), primary_key=True
    )
    detection_id: Mapped[UUID] = mapped_column(
        ForeignKey("detections.id", ondelete="RESTRICT"), primary_key=True
    )
    verdict: Mapped[FindingVerdict] = mapped_column(text_enum(FindingVerdict, "verdict"))
