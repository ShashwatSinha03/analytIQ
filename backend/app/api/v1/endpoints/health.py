"""Health check endpoint definition."""

from datetime import datetime, timezone
from fastapi import APIRouter, status
from app.core.config import get_settings
from app.schemas.health import HealthResponse

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Service Health Check",
    description="Returns current health status, version, and availability without exposing sensitive infrastructure.",
)
async def check_health() -> HealthResponse:
    """Check health and availability of the AnalytIQ API."""
    settings = get_settings()
    return HealthResponse(
        status="healthy",
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc).isoformat(),
        services={
            "api": "operational",
            "analytics_engine": "standby",
        },
    )
