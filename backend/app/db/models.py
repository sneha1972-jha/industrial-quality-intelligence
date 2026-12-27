"""Database tables."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, MetaData, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.core.inspection_types import (
    ImagingMethod,
    InspectionStage,
    InspectionStatus,
    InspectionTarget,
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
