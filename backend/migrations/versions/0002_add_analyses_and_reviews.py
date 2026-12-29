"""add analyses and reviews

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-29 23:11:09.055236
"""

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "analyses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("inspection_id", sa.Uuid(), nullable=False),
        sa.Column("image_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.String(length=50), nullable=True),
        sa.Column("model_kind", sa.String(length=30), nullable=True),
        sa.Column("model_name", sa.String(length=200), nullable=True),
        sa.Column("model_version", sa.String(length=100), nullable=True),
        sa.Column("model_sha256", sa.String(length=64), nullable=True),
        sa.Column("schema_version", sa.String(length=20), nullable=True),
        sa.Column("confidence_threshold", sa.Double(), nullable=True),
        sa.Column("image_width", sa.Integer(), nullable=True),
        sa.Column("image_height", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "model_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_analyses_model_sha256")
        ),
        sa.CheckConstraint(
            "status <> 'failed' OR (finished_at IS NOT NULL AND error_code IS NOT NULL)",
            name=op.f("ck_analyses_failed"),
        ),
        sa.CheckConstraint(
            "status <> 'running' OR (finished_at IS NULL AND error_code IS NULL)",
            name=op.f("ck_analyses_running"),
        ),
        sa.CheckConstraint(
            "status <> 'succeeded' OR (finished_at IS NOT NULL AND error_code IS NULL "
            "AND model_kind IS NOT NULL AND model_name IS NOT NULL "
            "AND model_version IS NOT NULL AND model_sha256 IS NOT NULL "
            "AND schema_version IS NOT NULL AND confidence_threshold IS NOT NULL "
            "AND image_width IS NOT NULL AND image_height IS NOT NULL)",
            name=op.f("ck_analyses_succeeded"),
        ),
        sa.CheckConstraint(
            "confidence_threshold BETWEEN 0 AND 1", name=op.f("ck_analyses_confidence_threshold")
        ),
        sa.CheckConstraint(
            "image_width > 0 AND image_height > 0", name=op.f("ck_analyses_image_size")
        ),
        sa.CheckConstraint(
            "status IN ('running', 'succeeded', 'failed')", name=op.f("ck_analyses_status")
        ),
        sa.CheckConstraint(
            "model_kind IN ('model', 'smoke_test', 'mock')", name=op.f("ck_analyses_model_kind")
        ),
        sa.ForeignKeyConstraint(
            ["image_id"],
            ["images.id"],
            name=op.f("fk_analyses_image_id_images"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["inspection_id"],
            ["inspections.id"],
            name=op.f("fk_analyses_inspection_id_inspections"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analyses")),
    )
    op.create_index(op.f("ix_analyses_inspection_id"), "analyses", ["inspection_id"], unique=False)
    op.create_index(
        "uq_analyses_running",
        "analyses",
        ["inspection_id"],
        unique=True,
        postgresql_where=sa.text("status = 'running'"),
    )
    op.create_table(
        "detections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("class_name", sa.String(length=100), nullable=False),
        sa.Column("class_label", sa.String(length=100), nullable=False),
        sa.Column("confidence", sa.Double(), nullable=False),
        sa.Column("x1", sa.Double(), nullable=False),
        sa.Column("y1", sa.Double(), nullable=False),
        sa.Column("x2", sa.Double(), nullable=False),
        sa.Column("y2", sa.Double(), nullable=False),
        sa.CheckConstraint("confidence BETWEEN 0 AND 1", name=op.f("ck_detections_confidence")),
        sa.CheckConstraint(
            "x1 >= 0 AND y1 >= 0 AND x1 < x2 AND y1 < y2", name=op.f("ck_detections_box")
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["analyses.id"],
            name=op.f("fk_detections_analysis_id_analyses"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_detections")),
        sa.UniqueConstraint("analysis_id", "position", name=op.f("uq_detections_analysis_id")),
    )
    op.create_table(
        "reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("inspection_id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=True),
        sa.Column("reviewer", sa.String(length=100), nullable=False),
        sa.Column("decision", sa.String(length=30), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("char_length(notes) <= 2000", name=op.f("ck_reviews_notes")),
        sa.CheckConstraint(
            "decision IN ('accepted', 'rejected', 'needs_follow_up')",
            name=op.f("ck_reviews_decision"),
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["analyses.id"],
            name=op.f("fk_reviews_analysis_id_analyses"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["inspection_id"],
            ["inspections.id"],
            name=op.f("fk_reviews_inspection_id_inspections"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reviews")),
        sa.UniqueConstraint("request_id", name=op.f("uq_reviews_request_id")),
    )
    op.create_index(op.f("ix_reviews_inspection_id"), "reviews", ["inspection_id"], unique=False)
    op.create_table(
        "review_findings",
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("detection_id", sa.Uuid(), nullable=False),
        sa.Column("verdict", sa.String(length=30), nullable=False),
        sa.CheckConstraint(
            "verdict IN ('confirmed', 'rejected', 'flagged')",
            name=op.f("ck_review_findings_verdict"),
        ),
        sa.ForeignKeyConstraint(
            ["detection_id"],
            ["detections.id"],
            name=op.f("fk_review_findings_detection_id_detections"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["reviews.id"],
            name=op.f("fk_review_findings_review_id_reviews"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("review_id", "detection_id", name=op.f("pk_review_findings")),
    )
    op.add_column(
        "inspections",
        sa.Column(
            "review_status", sa.String(length=30), server_default="not_reviewed", nullable=False
        ),
    )
    op.create_check_constraint(
        op.f("ck_inspections_review_status"),
        "inspections",
        "review_status IN ('not_reviewed', 'accepted', 'rejected', 'needs_follow_up')",
    )


def downgrade() -> None:
    # This deletes all analyses and reviews.
    op.drop_column("inspections", "review_status")
    op.drop_table("review_findings")
    op.drop_index(op.f("ix_reviews_inspection_id"), table_name="reviews")
    op.drop_table("reviews")
    op.drop_table("detections")
    op.drop_index(
        "uq_analyses_running", table_name="analyses", postgresql_where=sa.text("status = 'running'")
    )
    op.drop_index(op.f("ix_analyses_inspection_id"), table_name="analyses")
    op.drop_table("analyses")
