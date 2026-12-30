"""Health endpoints used by the frontend and by deployment tools."""

from fastapi import APIRouter, Request
from sqlalchemy import text

from app.api.v1.dependencies import document_errors
from app.api.v1.security import AnyAccount
from app.core.errors import ApiError
from app.db.session import SessionDependency
from app.integrations.inference import InferenceClient
from app.schemas.errors import ErrorResponse
from app.schemas.health import HealthResponse, InferenceHealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health")
async def get_health(request: Request) -> HealthResponse:
    """Report that the API process is running. Says nothing about the database."""
    return HealthResponse(status="ok", service=request.app.title, version=request.app.version)


@router.get("/health/ready", responses={503: {"model": ErrorResponse}})
def get_readiness(session: SessionDependency) -> ReadinessResponse:
    """Report whether the database answers. If not, the response is a 503 error."""
    session.execute(text("SELECT 1"))
    return ReadinessResponse(status="ready", database="ok")


@router.get("/health/inference", responses=document_errors(401, 503))
def get_inference_health(request: Request, _account: AnyAccount) -> InferenceHealthResponse:
    """Report which model the inference service uses. If it has none, this is a 503 error."""
    client: InferenceClient = request.app.state.inference_client
    health = client.health()
    if health is None:
        raise ApiError(503, "inference_unavailable", "The inference service is not available")
    if health.kind is None or health.model is None:
        raise ApiError(503, "model_unavailable", "The inference service has no usable model")
    return InferenceHealthResponse(
        status="ready",
        model_kind=health.kind,
        model_name=health.model.name,
        model_version=health.model.version,
    )
