"""Analytical operation and query execution API endpoints."""

from fastapi import APIRouter, Depends, Query, status
from app.analytics.engine import AnalyticsEngine
from app.schemas.analytics import (
    AnalyticsRequest,
    AnalyticsResponse,
    DatasetPreviewResponse,
    DatasetSchemaResponse,
)

router = APIRouter(prefix="/datasets/{dataset_id}", tags=["Analytics"])


def get_analytics_engine() -> AnalyticsEngine:
    """Dependency provider for AnalyticsEngine."""
    return AnalyticsEngine()


@router.post(
    "/analyze",
    response_model=AnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute Analytical Operation",
    description="Execute structured filtering, grouping, aggregation, time series, or statistical analysis.",
)
@router.post(
    "/analytics",
    response_model=AnalyticsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
    summary="Execute Analytical Operation (Alias)",
)
async def analyze_dataset(
    dataset_id: str,
    request: AnalyticsRequest,
    engine: AnalyticsEngine = Depends(get_analytics_engine),
) -> AnalyticsResponse:
    """Execute validated analytical query against dataset."""
    return engine.execute(dataset_id=dataset_id, request=request)


@router.get(
    "/schema",
    response_model=DatasetSchemaResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Dataset Schema",
    description="Retrieve columns, inferred data types, and counts necessary for query construction.",
)
async def get_dataset_schema(
    dataset_id: str,
    engine: AnalyticsEngine = Depends(get_analytics_engine),
) -> DatasetSchemaResponse:
    """Retrieve dataset schema overview."""
    return engine.get_dataset_schema(dataset_id=dataset_id)


@router.get(
    "/preview",
    response_model=DatasetPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Preview Dataset Records",
    description="Retrieve a bounded sample of dataset rows for inspection.",
)
async def get_dataset_preview(
    dataset_id: str,
    limit: int = Query(10, ge=1, le=100, description="Maximum preview rows to return (1-100)"),
    offset: int = Query(0, ge=0, description="Row offset for preview"),
    engine: AnalyticsEngine = Depends(get_analytics_engine),
) -> DatasetPreviewResponse:
    """Retrieve sample dataset records."""
    return engine.get_dataset_preview(dataset_id=dataset_id, limit=limit, offset=offset)
