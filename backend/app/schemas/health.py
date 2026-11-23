"""Pydantic schemas for health check and service status."""

from typing import Dict
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Schema representing application health check response."""

    status: str = Field(..., description="Overall system health status, e.g. 'healthy'")
    version: str = Field(..., description="Application semantic version")
    environment: str = Field(..., description="Deployment environment tier")
    timestamp: str = Field(..., description="ISO 8601 UTC timestamp of the health check")
    services: Dict[str, str] = Field(
        default_factory=lambda: {"api": "operational"},
        description="High-level availability map of essential system sub-services",
    )
