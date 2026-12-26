"""Health endpoint used by the frontend and by deployment tools."""

from fastapi import APIRouter, Request

from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health")
async def get_health(request: Request) -> HealthResponse:
    """Report that the API process is running.

    This does not claim anything about a database or AI service, because
    neither exists yet.
    """
    return HealthResponse(status="ok", service=request.app.title, version=request.app.version)
