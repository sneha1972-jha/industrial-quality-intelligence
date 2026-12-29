"""The HTTP interface of the inference service. Only the IQIP backend uses it."""

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Literal

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware
from steel_defects.inference.predictor import InvalidImageError

from iqip_inference.config import Settings
from iqip_inference.engines import Engine, EngineKind, ModelUnavailableError, load_engine

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 20 * 1024 * 1024  # the upload limit of the backend


class ServiceError(Exception):
    """An expected problem with a stable code, in the same format as in the backend."""

    def __init__(self, status_code: int, code: str, detail: str) -> None:
        super().__init__(detail)
        self.status_code, self.code, self.detail = status_code, code, detail


class ModelIdentity(BaseModel):
    name: str
    version: str
    sha256: str


class Health(BaseModel):
    status: Literal["ready", "unavailable"]
    kind: EngineKind | None = None
    model: ModelIdentity | None = None
    reason: str | None = None


class Prediction(BaseModel):
    kind: EngineKind
    class_labels: dict[int, str]
    # Exactly the format of ml/docs/output-contract.md
    result: dict[str, Any]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    logging.basicConfig(
        level=settings.log_level, format="%(asctime)s %(levelname)s [%(name)s] %(message)s"
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            engine = await run_in_threadpool(load_engine, settings)
        except ModelUnavailableError as error:
            # Keep running, so that the health check can explain the problem.
            app.state.problem = str(error)
            logger.error("No predictions are possible. %s", error)
        else:
            app.state.engine = engine
            logger.info("Loaded %s %s (%s)", *_identity(engine), engine.kind)
            if engine.kind is not EngineKind.MODEL:
                logger.warning("Results of kind %r are NOT real defect predictions", engine.kind)
        yield

    app = FastAPI(title="IQIP inference", version=version("iqip-inference"), lifespan=lifespan)
    app.state.engine = None
    app.state.problem = "The model is still loading"
    # One image at a time, because a prediction needs much memory and all processor cores.
    app.state.prediction_lock = threading.Lock()

    @app.middleware("http")
    async def refuse_browsers(request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Browsers always name the website that sends a form. The backend never does.
        if "origin" in request.headers:
            return _error(403, "browser_not_allowed", "Only the IQIP backend may use this service")
        return await call_next(request)

    # A hostile website could point its own name at this computer.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.exception_handler(ServiceError)
    async def handle_service_error(_request: Request, error: ServiceError) -> JSONResponse:
        return _error(error.status_code, error.code, error.detail)

    @app.get("/health", response_model_exclude_none=True)
    async def health() -> Health:
        """The process runs. "status" says whether it can also make predictions."""
        engine: Engine | None = app.state.engine
        if engine is None:
            return Health(status="unavailable", reason=app.state.problem)
        return Health(
            status="ready", kind=engine.kind, model=ModelIdentity.model_validate(engine.identity)
        )

    @app.post("/v1/predictions")
    async def predict(request: Request) -> Prediction:
        """Find defects in the JPEG or PNG image that is the body of the request."""
        engine: Engine | None = app.state.engine
        if engine is None:
            raise ServiceError(503, "model_unavailable", app.state.problem)
        content = await _read_image(request)
        try:
            result = await run_in_threadpool(_predict, engine, content, app.state.prediction_lock)
        except InvalidImageError as error:
            raise ServiceError(422, "invalid_image", str(error)) from error
        except Exception as error:
            logger.exception("The prediction failed")
            raise ServiceError(500, "prediction_failed", "The prediction failed") from error
        logger.info("%d detections by %s %s", len(result["detections"]), *_identity(engine))
        return Prediction(kind=engine.kind, class_labels=engine.class_labels, result=result)

    return app


def _identity(engine: Engine) -> tuple[str, str]:
    return engine.identity["name"], engine.identity["version"]


def _error(status_code: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"code": code, "detail": detail})


async def _read_image(request: Request) -> bytes:
    """Receive the image, but stop as soon as it is larger than allowed."""
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > MAX_IMAGE_BYTES:
            raise ServiceError(413, "image_too_large", "The image must not be larger than 20 MB")
    return bytes(content)


def _predict(engine: Engine, content: bytes, lock: threading.Lock) -> dict[str, Any]:
    # The predictor reads files. The copy is deleted immediately after the prediction.
    with lock, TemporaryDirectory(prefix="iqip-") as folder:
        file = Path(folder) / "image"
        file.write_bytes(content)
        return engine.predict(file)
