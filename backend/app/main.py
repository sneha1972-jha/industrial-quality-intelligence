"""Builds the IQIP backend API.

Start it with: uvicorn app.main:create_app --factory
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker

from app.api.health import router as health_router
from app.api.v1.images import router as images_router
from app.api.v1.inspections import router as inspections_router
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handling
from app.core.logging import configure_logging
from app.core.request_checks import register_request_checks
from app.db.session import create_database_engine
from app.integrations.image_storage import LocalImageStorage

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Tests can pass their own settings.

    There is no global `app` object, so importing this module never reads
    the environment or a personal .env file.
    """
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    engine = create_database_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()  # close database connections when the server stops

    app = FastAPI(title="IQIP API", version=version("iqip-backend"), lifespan=lifespan)
    app.state.session_factory = sessionmaker(engine, expire_on_commit=False)
    app.state.image_storage = LocalImageStorage(settings.image_storage_dir)

    # The middleware added last is outermost. CORS must stay last so that
    # every response, including an unexpected error, gets CORS headers.
    register_request_checks(app, settings.cors_origins)
    register_error_handling(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
    )

    app.include_router(health_router)
    app.include_router(inspections_router, prefix="/api/v1")
    app.include_router(images_router, prefix="/api/v1")

    logger.info("IQIP API configured for the %s environment", settings.environment)
    return app
