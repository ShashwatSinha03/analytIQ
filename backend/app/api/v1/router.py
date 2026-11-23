"""API v1 root router aggregating all v1 sub-routers."""

from fastapi import APIRouter
from app.api.v1.endpoints import health

api_router = APIRouter()

# Mount health endpoint -> /api/v1/health
api_router.include_router(health.router, tags=["Health"])
