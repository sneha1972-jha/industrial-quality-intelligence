"""Connects Alembic to the IQIP models and settings."""

from alembic import context
from pydantic import SecretStr

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.models import Base
from app.db.session import create_database_engine


def get_database_url() -> SecretStr:
    """Use the address given by the tests, or else the application settings."""
    test_url: SecretStr | None = context.config.attributes.get("database_url")
    if test_url is not None:
        return test_url
    settings = get_settings()
    configure_logging(settings.log_level)
    return settings.database_url


def run_migrations() -> None:
    if context.is_offline_mode():
        # "alembic upgrade head --sql" prints the SQL without connecting.
        context.configure(
            dialect_name="postgresql", target_metadata=Base.metadata, literal_binds=True
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_database_engine(get_database_url())
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
