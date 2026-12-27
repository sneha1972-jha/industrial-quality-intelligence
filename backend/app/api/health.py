"""Health endpoints used by the frontend and by deployment tools."""

from fastapi import APIRouter, Request
from sqlalchemy import text

from app.db.session import SessionDependency
from app.schemas.errors import ErrorResponse
from app.schemas.health import HealthResponse, ReadinessResponse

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
