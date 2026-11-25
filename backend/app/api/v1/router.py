"""API v1 root router aggregating all v1 sub-routers."""

from fastapi import APIRouter
from app.api.v1.endpoints import analytics, datasets, health, investigations, ml, planning

api_router = APIRouter()

# Mount health endpoint -> /api/v1/health
api_router.include_router(health.router, tags=["Health"])

# Mount datasets endpoints -> /api/v1/datasets
api_router.include_router(datasets.router)

# Mount analytics endpoints -> /api/v1/datasets/{dataset_id}/...
api_router.include_router(analytics.router)

# Mount ML endpoints -> /api/v1/datasets/{dataset_id}/ml/...
api_router.include_router(ml.router)

# Mount Planning endpoints -> /api/v1/datasets/{dataset_id}/plan
api_router.include_router(planning.router)

# Mount Investigation endpoints -> /api/v1/...
api_router.include_router(investigations.router)
