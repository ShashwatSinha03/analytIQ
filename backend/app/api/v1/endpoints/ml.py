"""Machine learning API endpoints for anomaly detection and clustering."""

from fastapi import APIRouter, Depends, status
from app.ml.engine import MLEngine
from app.schemas.ml import (
    AnomalyDetectionRequest,
    AnomalyDetectionResponse,
    ClusteringRequest,
    ClusteringResponse,
)

router = APIRouter(prefix="/datasets/{dataset_id}/ml", tags=["Machine Learning"])


def get_ml_engine() -> MLEngine:
    """Dependency provider for MLEngine."""
    return MLEngine()


@router.post(
    "/anomalies",
    response_model=AnomalyDetectionResponse,
    status_code=status.HTTP_200_OK,
    summary="Detect Statistical Anomalies",
    description="Identify statistical outliers using Isolation Forest or a Robust Z-Score / MAD baseline.",
)
async def detect_anomalies(
    dataset_id: str,
    request: AnomalyDetectionRequest,
    engine: MLEngine = Depends(get_ml_engine),
) -> AnomalyDetectionResponse:
    """Execute anomaly detection on the specified dataset."""
    return engine.detect_anomalies(dataset_id=dataset_id, request=request)


@router.post(
    "/clusters",
    response_model=ClusteringResponse,
    status_code=status.HTTP_200_OK,
    summary="Discover Clusters",
    description="Discover natural groupings and cluster profiles using K-Means or DBSCAN with mathematical evaluation.",
)
async def discover_clusters(
    dataset_id: str,
    request: ClusteringRequest,
    engine: MLEngine = Depends(get_ml_engine),
) -> ClusteringResponse:
    """Execute unsupervised clustering and evaluation on the specified dataset."""
    return engine.cluster(dataset_id=dataset_id, request=request)
