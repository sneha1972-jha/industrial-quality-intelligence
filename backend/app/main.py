"""Builds the IQIP backend API.

Start it with: uvicorn app.main:create_app --factory
"""

import logging
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import timedelta
from importlib.metadata import version

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker

from app.api.health import router as health_router
from app.api.v1.analyses import router as analyses_router
from app.api.v1.auth import router as auth_router
from app.api.v1.images import router as images_router
from app.api.v1.inspections import router as inspections_router
from app.api.v1.reports import router as reports_router
from app.api.v1.reviews import router as reviews_router
from app.api.v1.users import router as users_router
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handling
from app.core.logging import configure_logging
from app.core.request_checks import register_request_checks, register_security_headers
from app.db.session import create_database_engine
from app.integrations.image_storage import LocalImageStorage
from app.integrations.inference import InferenceClient
from app.services.accounts import SessionLimits
from app.services.analyses import AnalysisRunner

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Tests can pass their own settings.

    There is no global `app` object, so importing this module never reads
    the environment or a personal .env file.
    """
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    engine = create_database_engine(settings.database_url)
    timeout = settings.inference_timeout_seconds
    inference = InferenceClient(settings.inference_url, timeout)
    # One analysis at a time, because the inference service also handles one image at a time.
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="analysis")

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        # Waiting analyses are dropped. They can be started again when they are stale.
        executor.shutdown(wait=False, cancel_futures=True)
        inference.close()
        engine.dispose()  # close database connections when the server stops

    app = FastAPI(
        title="IQIP API",
        version=version("iqip-backend"),
        lifespan=lifespan,
        # The documentation is only for developers.
        openapi_url=None if settings.environment == "production" else "/openapi.json",
    )
    app.state.settings = settings
    app.state.session_limits = SessionLimits(
        idle=timedelta(minutes=settings.session_idle_minutes),
        total=timedelta(hours=settings.session_hours),
    )
    session_factory = sessionmaker(engine, expire_on_commit=False)
    storage = LocalImageStorage(settings.image_storage_dir)
    app.state.session_factory = session_factory
    app.state.image_storage = storage
    app.state.inference_client = inference
    app.state.analysis_runner = AnalysisRunner(
        session_factory, storage, inference, executor, timeout
    )

    # The middleware added last is outermost. CORS must stay last so that
    # every response, including an unexpected error, gets CORS headers.
    register_request_checks(app, settings.cors_origins, settings.session_cookie)
    register_error_handling(app)
    register_security_headers(app, settings.uses_https)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH"],
        allow_credentials=True,  # lets the frontend send the session cookie
        expose_headers=["Retry-After"],
    )

    app.include_router(health_router)
    app.include_router(inspections_router, prefix="/api/v1")
    app.include_router(analyses_router, prefix="/api/v1")
    app.include_router(reviews_router, prefix="/api/v1")
    app.include_router(images_router, prefix="/api/v1")
    app.include_router(reports_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(users_router, prefix="/api/v1")

    logger.info("IQIP API configured for the %s environment", settings.environment)
    return app
