"""Performance benchmark suite evaluating dataset ingestion, profiling, DuckDB analytics, and ML scaling across dataset sizes.

NOTE: Measurements in this suite are local, environment-specific baseline measurements.
Production execution times will vary based on hardware specifications, persistent disk I/O,
allocated vCPUs/memory, and virtualization overhead.
"""

import io
import time
import pytest
import numpy as np
import pandas as pd
from starlette.datastructures import UploadFile

from app.ingestion.service import IngestionService
from app.ingestion.storage import LocalFileStorage
from app.ingestion.metadata_store import LocalMetadataStore
from app.analytics.engine import AnalyticsEngine
from app.ml.engine import MLEngine
from app.schemas.analytics import (
    AggregationClause,
    AggregationFunction,
    AnalyticsRequest,
    FilterClause,
    FilterOperator,
)
from app.schemas.ml import AnomalyDetectionRequest, ClusteringRequest, ScalingMethod


def generate_benchmark_df(n_rows: int) -> pd.DataFrame:
    """Generate reproducible synthetic benchmark dataset."""
    rng = np.random.default_rng(42)
    categories = ["North", "South", "East", "West", "Central"]
    segments = ["Consumer", "Corporate", "Home Office"]
    
    return pd.DataFrame({
        "id": np.arange(n_rows),
        "region": rng.choice(categories, size=n_rows),
        "segment": rng.choice(segments, size=n_rows),
        "sales": rng.uniform(10.0, 5000.0, size=n_rows),
        "profit": rng.normal(150.0, 50.0, size=n_rows),
        "quantity": rng.integers(1, 20, size=n_rows),
    })


@pytest.mark.parametrize("size_label,n_rows", [
    ("1K", 1_000),
    ("10K", 10_000),
    ("50K", 50_000),
])
@pytest.mark.asyncio
async def test_benchmark_ingestion_and_profiling(tmp_path, size_label, n_rows):
    """Benchmark end-to-end ingestion and statistical data profiling latency."""
    df = generate_benchmark_df(n_rows)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    
    upload_file = UploadFile(
        file=io.BytesIO(csv_bytes),
        filename=f"benchmark_{size_label}.csv",
        size=len(csv_bytes),
    )
    
    storage = LocalFileStorage(tmp_path / "data")
    meta_store = LocalMetadataStore(tmp_path / "meta")
    service = IngestionService(storage=storage, metadata_store=meta_store)
    
    t0 = time.perf_counter()
    detail = await service.ingest_dataset(upload_file)
    t1 = time.perf_counter()
    
    duration = t1 - t0
    assert detail is not None
    assert detail.metadata.row_count == n_rows
    assert len(detail.profile.columns) == 6
    
    # Assert reasonable execution bounds: 50K rows profiling should complete in < 5 seconds
    assert duration < 5.0, f"Profiling for {size_label} took {duration:.2f}s (exceeded 5.0s budget)"


@pytest.mark.parametrize("size_label,n_rows", [
    ("1K", 1_000),
    ("10K", 10_000),
    ("50K", 50_000),
])
@pytest.mark.asyncio
async def test_benchmark_duckdb_analytics_latency(tmp_path, size_label, n_rows):
    """Benchmark DuckDB analytical query latency across aggregations and filters."""
    df = generate_benchmark_df(n_rows)
    storage = LocalFileStorage(tmp_path / "data")
    meta_store = LocalMetadataStore(tmp_path / "meta")
    service = IngestionService(storage=storage, metadata_store=meta_store)
    
    detail = await service.ingest_dataset(UploadFile(
        file=io.BytesIO(df.to_csv(index=False).encode("utf-8")),
        filename=f"analytics_{size_label}.csv",
    ))
    
    engine = AnalyticsEngine(storage=storage, metadata_store=meta_store)
    
    # 1. Grouped Aggregation query
    req = AnalyticsRequest(
        group_by=["region", "segment"],
        aggregations=[
            AggregationClause(column="sales", function=AggregationFunction.SUM, alias="total_sales"),
            AggregationClause(column="profit", function=AggregationFunction.AVERAGE, alias="avg_profit"),
        ],
        filters=[FilterClause(column="sales", operator=FilterOperator.GREATER_THAN, value=50.0)],
        limit=100,
    )
    
    t0 = time.perf_counter()
    res = engine.execute(detail.metadata.dataset_id, req)
    t1 = time.perf_counter()
    
    duration = t1 - t0
    assert res is not None
    assert res.total_rows > 0
    # DuckDB query should complete under 1.0 second even on 50K rows
    assert duration < 1.0, f"DuckDB query for {size_label} took {duration:.3f}s (exceeded 1.0s budget)"


@pytest.mark.parametrize("size_label,n_rows", [
    ("1K", 1_000),
    ("10K", 10_000),
    ("50K", 50_000),
])
@pytest.mark.asyncio
async def test_benchmark_ml_anomaly_and_clustering_latency(tmp_path, size_label, n_rows):
    """Benchmark ML execution latency for Isolation Forest anomaly detection and K-Means clustering."""
    df = generate_benchmark_df(n_rows)
    storage = LocalFileStorage(tmp_path / "data")
    meta_store = LocalMetadataStore(tmp_path / "meta")
    service = IngestionService(storage=storage, metadata_store=meta_store)
    
    detail = await service.ingest_dataset(UploadFile(
        file=io.BytesIO(df.to_csv(index=False).encode("utf-8")),
        filename=f"ml_{size_label}.csv",
    ))
    
    ml_engine = MLEngine(storage=storage, metadata_store=meta_store)
    
    # 1. Isolation Forest Anomaly Detection
    anomaly_req = AnomalyDetectionRequest(
        features=["sales", "profit", "quantity"],
        contamination=0.05,
    )
    t0 = time.perf_counter()
    anomaly_res = ml_engine.detect_anomalies(detail.metadata.dataset_id, anomaly_req)
    t1 = time.perf_counter()
    anomaly_duration = t1 - t0
    
    assert anomaly_res is not None
    assert anomaly_res.anomalies_detected > 0
    # Isolation Forest should run well within the 30s query timeout on 50K rows
    assert anomaly_duration < 10.0, f"Anomaly detection for {size_label} took {anomaly_duration:.2f}s"

    # 2. K-Means Clustering (sample limit applied if dataset exceeds 10K rows for silhouette)
    cluster_req = ClusteringRequest(
        features=["sales", "profit"],
        n_clusters=4,
        scaling=ScalingMethod.ROBUST,
    )
    t2 = time.perf_counter()
    cluster_res = ml_engine.cluster(detail.metadata.dataset_id, cluster_req)
    t3 = time.perf_counter()
    cluster_duration = t3 - t2
    
    assert cluster_res is not None
    assert cluster_res.cluster_count == 4
    assert cluster_duration < 10.0, f"Clustering for {size_label} took {cluster_duration:.2f}s"
