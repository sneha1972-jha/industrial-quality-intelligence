"""Builds the IQIP backend API.

Start it with: uvicorn app.main:create_app --factory
"""

import logging
from importlib.metadata import version

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handling
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Tests can pass their own settings.

    There is no global `app` object, so importing this module never reads
    the environment or a personal .env file.
    """
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="IQIP API", version=version("iqip-backend"))

    # The middleware added last is outermost. CORS must stay last so that
    # every response, including an unexpected error, gets CORS headers.
    register_error_handling(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],  # extend when endpoints that change data are added
    )

    app.include_router(health_router)

    logger.info("IQIP API configured for the %s environment", settings.environment)
    return app
