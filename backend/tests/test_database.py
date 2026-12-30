"""Migrations, constraints and the protection of other databases."""

from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from pydantic import SecretStr
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.inspection_types import (
    ImagingMethod,
    InspectionStage,
    InspectionStatus,
    InspectionTarget,
    ReviewStatus,
)
from app.db.models import Image, Inspection
from tests import database


def new_inspection(**changes: Any) -> Inspection:
    values = {
        "target": InspectionTarget.WELD,
        "imaging_method": ImagingMethod.VISUAL,
        "stage": InspectionStage.FINAL,
    }
    return Inspection(**{**values, **changes})


def new_image(**changes: Any) -> Image:
    values = {
        "storage_key": f"2026/12/{uuid4()}.png",
        "original_filename": "part.png",
        "media_type": "image/png",
        "byte_size": 1000,
        "width": 64,
        "height": 48,
        "sha256": "a" * 64,
    }
    return Image(**{**values, **changes})


@pytest.mark.parametrize("name", ["iqip", "iqip_test_copy", "test", "iqip_TEST"])
def test_only_databases_ending_in_test_are_accepted(name: str) -> None:
    url = SecretStr(f"postgresql+psycopg://iqip_app:pw@localhost/{name}")

    with pytest.raises(ValueError, match="must end in _test"):
        database.require_test_database(url)


def test_missing_test_database_fails_in_ci_and_skips_elsewhere(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(database.DatabaseTestSettings.model_config, "env_file", None)

    monkeypatch.setenv("CI", "true")
    with pytest.raises(pytest.fail.Exception, match="IQIP_TEST_DATABASE_URL"):
        database.find_test_database()

    monkeypatch.delenv("CI")
    with pytest.raises(pytest.skip.Exception, match="IQIP_TEST_DATABASE_URL"):
        database.find_test_database()


def test_tests_are_connected_to_the_test_database(engine: Engine) -> None:
    with engine.connect() as connection:
        name, role, is_superuser = connection.execute(
            text(
                "SELECT current_database(), current_user, rolsuper "
                "FROM pg_roles WHERE rolname = current_user"
            )
        ).one()

    assert name.endswith("_test")
    assert role != "postgres"
    assert not is_superuser


def test_migrations_can_be_reversed_and_match_the_models(
    engine: Engine, database_url: SecretStr
) -> None:
    config = database.alembic_config(database_url)
    try:
        command.downgrade(config, "base")
        assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    finally:
        command.upgrade(config, "head")

    assert set(inspect(engine).get_table_names()) == {
        *("alembic_version", "images", "inspections"),
        *("analyses", "detections", "reviews", "review_findings"),
        *("users", "user_roles", "user_sessions", "login_attempts", "audit_events"),
    }
    command.check(config)  # fails if the models contain a change without a migration


def test_new_inspection_gets_its_defaults(engine: Engine) -> None:
    with Session(engine) as session:
        inspection = new_inspection()
        session.add(inspection)
        session.commit()

        assert inspection.status is InspectionStatus.PENDING
        assert inspection.batch_reference is None
        assert inspection.created_at.tzinfo is not None
        assert inspection.updated_at == inspection.created_at


def test_updated_at_changes_with_the_inspection(engine: Engine) -> None:
    with Session(engine) as session:
        inspection = new_inspection()
        session.add(inspection)
        session.commit()
        inspection.status = InspectionStatus.PROCESSING
        session.commit()

        assert inspection.updated_at > inspection.created_at


def test_one_inspection_can_have_several_images(engine: Engine) -> None:
    with Session(engine) as session:
        inspection = new_inspection(images=[new_image(), new_image()])
        session.add(inspection)
        session.commit()
        session.expire_all()

        assert len(inspection.images) == 2
        assert inspection.images[0].inspection is inspection


@pytest.mark.parametrize(
    ("column", "values"),
    [
        ("target", list(InspectionTarget)),
        ("imaging_method", list(ImagingMethod)),
        ("stage", list(InspectionStage)),
        ("status", list(InspectionStatus)),
        ("review_status", list(ReviewStatus)),
    ],
)
def test_database_accepts_exactly_the_known_values(
    engine: Engine, column: str, values: list[str]
) -> None:
    """Alembic does not compare CHECK constraints, so this keeps them equal to the enums."""
    with Session(engine) as session:
        session.add_all(new_inspection(**{column: value}) for value in values)
        session.commit()

        with pytest.raises(IntegrityError, match=f"ck_inspections_{column}"):
            session.execute(text(f"UPDATE inspections SET {column} = 'unknown'"))


@pytest.mark.parametrize(
    ("constraint", "changes"),
    [
        ("ck_images_media_type", {"media_type": "image/tiff"}),
        ("ck_images_byte_size", {"byte_size": 0}),
        ("ck_images_dimensions", {"width": 0}),
        ("ck_images_dimensions", {"height": -1}),
        ("ck_images_sha256", {"sha256": "A" * 64}),
    ],
)
def test_impossible_image_facts_are_refused(
    engine: Engine, constraint: str, changes: dict[str, Any]
) -> None:
    with Session(engine) as session:
        session.add(new_inspection(images=[new_image(**changes)]))
        with pytest.raises(IntegrityError, match=constraint):
            session.flush()


@pytest.mark.parametrize(
    ("constraint", "break_rule"),
    [
        (
            "uq_images_storage_key",
            lambda: new_inspection(images=[new_image(storage_key="same") for _ in range(2)]),
        ),
        ("fk_images_inspection_id_inspections", lambda: new_image(inspection_id=uuid4())),
    ],
)
def test_broken_relationships_are_refused(
    engine: Engine, constraint: str, break_rule: Callable[[], Any]
) -> None:
    with Session(engine) as session:
        session.add(break_rule())
        with pytest.raises(IntegrityError, match=constraint):
            session.flush()


def test_inspection_with_images_cannot_be_deleted(engine: Engine) -> None:
    with Session(engine) as session:
        inspection = new_inspection(images=[new_image()])
        session.add(inspection)
        session.commit()

        session.delete(inspection)
        with pytest.raises(IntegrityError, match="fk_images_inspection_id_inspections"):
            session.flush()
