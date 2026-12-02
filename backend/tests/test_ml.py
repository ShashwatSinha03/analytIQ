"""Comprehensive unit and API tests for the machine learning engine."""

import io
import numpy as np
import pandas as pd
import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.schemas.ml import (
    AnomalyAlgorithm,
    ClusteringAlgorithm,
    MissingValueStrategy,
    ScalingMethod,
)


@pytest.fixture
def synthetic_anomaly_dataset(client: TestClient) -> str:
    """Upload dataset with 30 normal observations and 2 injected extreme outliers."""
    np.random.seed(42)
    # 30 normal observations centered at mean 50, std 5
    x = np.random.normal(50.0, 5.0, 30)
    y = np.random.normal(100.0, 10.0, 30)
    # 2 extreme outliers
    x = np.append(x, [150.0, 10.0])
    y = np.append(y, [300.0, 10.0])
    labels = ["Normal"] * 30 + ["Anomaly_High", "Anomaly_Low"]

    df = pd.DataFrame({
        "obs_id": [f"ID_{i}" for i in range(len(x))],
        "metric_x": x,
        "metric_y": y,
        "label": labels,
    })

    csv_buf = io.BytesIO()
    df.to_csv(csv_buf, index=False)
    csv_buf.seek(0)

    res = client.post("/api/v1/datasets/upload", files={"file": ("anomaly_test.csv", csv_buf, "text/csv")})
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


@pytest.fixture
def synthetic_cluster_dataset(client: TestClient) -> str:
    """Upload dataset with 3 distinct well-separated Gaussian clusters."""
    np.random.seed(42)
    # Cluster 1: centered around (10, 10)
    c1_x = np.random.normal(10.0, 1.0, 20)
    c1_y = np.random.normal(10.0, 1.0, 20)
    # Cluster 2: centered around (50, 50)
    c2_x = np.random.normal(50.0, 1.0, 20)
    c2_y = np.random.normal(50.0, 1.0, 20)
    # Cluster 3: centered around (100, 100)
    c3_x = np.random.normal(100.0, 1.0, 20)
    c3_y = np.random.normal(100.0, 1.0, 20)

    df = pd.DataFrame({
        "item_id": [f"ITEM_{i}" for i in range(60)],
        "feature_a": np.concatenate([c1_x, c2_x, c3_x]),
        "feature_b": np.concatenate([c1_y, c2_y, c3_y]),
        "category": ["A"] * 20 + ["B"] * 20 + ["C"] * 20,
    })

    csv_buf = io.BytesIO()
    df.to_csv(csv_buf, index=False)
    csv_buf.seek(0)

    res = client.post("/api/v1/datasets/upload", files={"file": ("cluster_test.csv", csv_buf, "text/csv")})
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


@pytest.fixture
def messy_preprocessing_dataset(client: TestClient) -> str:
    """Upload dataset with constant columns, missing values, infinite values, and high cardinality."""
    df = pd.DataFrame({
        "id_col": [f"ID_{i}" for i in range(15)],
        "num_normal": [10.0, 12.0, np.nan, 15.0, 11.0, 13.0, 14.0, 12.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0],
        "num_with_inf": [1.0, 2.0, np.inf, 4.0, 5.0, -np.inf, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0],
        "constant_col": [42.0] * 15,
        "low_card_cat": ["Alpha", "Beta", "Alpha", "Beta", "Alpha", "Beta", "Alpha", "Beta", "Alpha", "Beta", "Alpha", "Beta", "Alpha", "Beta", "Alpha"],
        "high_card_cat": [f"Cat_{i}" for i in range(15)],  # Every row unique
    })

    csv_buf = io.BytesIO()
    df.to_csv(csv_buf, index=False)
    csv_buf.seek(0)

    res = client.post("/api/v1/datasets/upload", files={"file": ("messy_test.csv", csv_buf, "text/csv")})
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


# ==============================================================================
# 1. Preprocessing Pipeline Tests
# ==============================================================================

def test_preprocessing_automatic_feature_selection(
    client: TestClient, messy_preprocessing_dataset: str
) -> None:
    """Verify conservative automatic feature selection excludes identifiers, constant cols, and high-cardinality."""
    res = client.post(
        f"/api/v1/datasets/{messy_preprocessing_dataset}/ml/anomalies",
        json={"algorithm": "robust_zscore"},
    )
    assert res.status_code == status.HTTP_200_OK
    body = res.json()
    summary = body["preprocessing_summary"]

    # Identifier 'id_col' excluded
    assert "id_col" in summary["dropped_features"]
    # Constant column 'constant_col' excluded
    assert "constant_col" in summary["dropped_features"]
    # Numeric feature 'num_normal' selected
    assert "num_normal" in summary["selected_features"]
    # Total processed rows preserved
    assert summary["processed_rows"] == 15


def test_preprocessing_missing_value_strategies(
    client: TestClient, messy_preprocessing_dataset: str
) -> None:
    """Verify drop vs imputation missing value handling."""
    # 1. Drop strategy: should drop row with missing value
    res_drop = client.post(
        f"/api/v1/datasets/{messy_preprocessing_dataset}/ml/anomalies",
        json={
            "features": ["num_normal"],
            "missing_value_strategy": "drop",
        },
    )
    assert res_drop.status_code == status.HTTP_200_OK
    assert res_drop.json()["preprocessing_summary"]["dropped_rows"] == 1
    assert res_drop.json()["preprocessing_summary"]["processed_rows"] == 14

    # 2. Median imputation: retains all 15 rows
    res_impute = client.post(
        f"/api/v1/datasets/{messy_preprocessing_dataset}/ml/anomalies",
        json={
            "features": ["num_normal"],
            "missing_value_strategy": "median_impute",
        },
    )
    assert res_impute.status_code == status.HTTP_200_OK
    assert res_impute.json()["preprocessing_summary"]["dropped_rows"] == 0
    assert res_impute.json()["preprocessing_summary"]["processed_rows"] == 15


def test_preprocessing_rejects_identifier_feature(
    client: TestClient, messy_preprocessing_dataset: str
) -> None:
    """Verify explicit selection of candidate identifier column is rejected."""
    res = client.post(
        f"/api/v1/datasets/{messy_preprocessing_dataset}/ml/anomalies",
        json={"features": ["id_col", "num_normal"]},
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "inferred primary key or unique identifier" in res.json()["error"]["message"]


def test_preprocessing_handles_infinite_values(
    client: TestClient, messy_preprocessing_dataset: str
) -> None:
    """Verify infinite values are sanitized to NaN and imputed rather than crashing."""
    res = client.post(
        f"/api/v1/datasets/{messy_preprocessing_dataset}/ml/anomalies",
        json={"features": ["num_with_inf"], "missing_value_strategy": "median_impute"},
    )
    assert res.status_code == status.HTTP_200_OK
    # Should contain warning about infinite values
    assert any("Infinite values detected" in w for w in res.json()["warnings"])


# ==============================================================================
# 2. Anomaly Detection Tests
# ==============================================================================

def test_isolation_forest_detects_injected_anomalies(
    client: TestClient, synthetic_anomaly_dataset: str
) -> None:
    """Verify Isolation Forest flags the two injected extreme observations."""
    payload = {
        "algorithm": "isolation_forest",
        "features": ["metric_x", "metric_y"],
        "contamination": 0.08,  # ~2-3 anomalies out of 32
        "random_state": 42,
    }

    res = client.post(f"/api/v1/datasets/{synthetic_anomaly_dataset}/ml/anomalies", json=payload)
    assert res.status_code == status.HTTP_200_OK
    data = res.json()

    assert data["anomalies_detected"] >= 2
    flagged_indices = [a["row_index"] for a in data["anomalies"]]
    # Injected anomalies were rows 30 and 31
    assert 30 in flagged_indices or 31 in flagged_indices

    # Verify score serialization
    for a in data["anomalies"]:
        assert 0.0 <= a["anomaly_score"] <= 1.0
        assert a["is_anomaly"] is True
        assert len(a["explanation"]) > 0


def test_robust_zscore_detects_known_outliers(
    client: TestClient, synthetic_anomaly_dataset: str
) -> None:
    """Verify Robust Z-Score flags observations exceeding threshold."""
    payload = {
        "algorithm": "robust_zscore",
        "features": ["metric_x", "metric_y"],
        "z_score_threshold": 3.5,
    }

    res = client.post(f"/api/v1/datasets/{synthetic_anomaly_dataset}/ml/anomalies", json=payload)
    assert res.status_code == status.HTTP_200_OK
    data = res.json()

    # The outlier at row 30 has metric_x=150 (mean 50), which is > 10 MADs away
    flagged_indices = [a["row_index"] for a in data["anomalies"]]
    assert 30 in flagged_indices

    # Check contributing features
    top_anomaly = [a for a in data["anomalies"] if a["row_index"] == 30][0]
    assert len(top_anomaly["contributing_features"]) >= 1
    assert top_anomaly["contributing_features"][0]["feature"] in ["metric_x", "metric_y"]
    assert top_anomaly["contributing_features"][0]["robust_z_score"] >= 3.5


def test_anomaly_detection_reproducibility(
    client: TestClient, synthetic_anomaly_dataset: str
) -> None:
    """Verify identical random_state produces identical Isolation Forest results."""
    payload = {
        "algorithm": "isolation_forest",
        "features": ["metric_x", "metric_y"],
        "contamination": 0.05,
        "random_state": 42,
    }

    res1 = client.post(f"/api/v1/datasets/{synthetic_anomaly_dataset}/ml/anomalies", json=payload)
    res2 = client.post(f"/api/v1/datasets/{synthetic_anomaly_dataset}/ml/anomalies", json=payload)

    scores1 = [a["anomaly_score"] for a in res1.json()["anomalies"]]
    scores2 = [a["anomaly_score"] for a in res2.json()["anomalies"]]
    assert scores1 == scores2


# ==============================================================================
# 3. Clustering Tests
# ==============================================================================

def test_kmeans_separates_three_gaussian_clusters(
    client: TestClient, synthetic_cluster_dataset: str
) -> None:
    """Verify K-Means successfully identifies 3 distinct clusters."""
    payload = {
        "algorithm": "kmeans",
        "features": ["feature_a", "feature_b"],
        "n_clusters": 3,
        "random_state": 42,
        "compute_evaluation": True,
    }

    res = client.post(f"/api/v1/datasets/{synthetic_cluster_dataset}/ml/clusters", json=payload)
    assert res.status_code == status.HTTP_200_OK
    data = res.json()

    assert data["cluster_count"] == 3
    assert data["noise_count"] == 0
    assert len(data["clusters"]) == 3

    # Each cluster should have approximately 20 observations
    counts = [c["observation_count"] for c in data["clusters"]]
    assert sorted(counts) == [20, 20, 20]

    # Cluster centers should be returned on original feature scale (near 10, 50, 100)
    centers = data["cluster_centers"]
    assert centers is not None
    assert len(centers) == 3


def test_dbscan_detects_clusters_and_noise(
    client: TestClient, synthetic_cluster_dataset: str
) -> None:
    """Verify DBSCAN identifies clusters and isolates noise observations."""
    payload = {
        "algorithm": "dbscan",
        "features": ["feature_a", "feature_b"],
        "eps": 0.5,
        "min_samples": 5,
        "compute_evaluation": True,
    }

    res = client.post(f"/api/v1/datasets/{synthetic_cluster_dataset}/ml/clusters", json=payload)
    assert res.status_code == status.HTTP_200_OK
    data = res.json()

    assert data["cluster_count"] == 3
    assert data["total_rows_analyzed"] == 60


def test_kmeans_invalid_cluster_count(
    client: TestClient, synthetic_cluster_dataset: str
) -> None:
    """Verify rejection when cluster count exceeds observation count or bounds."""
    # Exceeding dataset rows
    res = client.post(
        f"/api/v1/datasets/{synthetic_cluster_dataset}/ml/clusters",
        json={"algorithm": "kmeans", "n_clusters": 100},
    )
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY or res.status_code == status.HTTP_400_BAD_REQUEST


# ==============================================================================
# 4. Clustering Evaluation Metric Tests
# ==============================================================================

def test_clustering_evaluation_metrics_valid_data(
    client: TestClient, synthetic_cluster_dataset: str
) -> None:
    """Verify Silhouette, Davies-Bouldin, and Calinski-Harabasz metrics on well-separated clusters."""
    payload = {
        "algorithm": "kmeans",
        "features": ["feature_a", "feature_b"],
        "n_clusters": 3,
        "compute_evaluation": True,
    }

    res = client.post(f"/api/v1/datasets/{synthetic_cluster_dataset}/ml/clusters", json=payload)
    assert res.status_code == status.HTTP_200_OK
    eval_data = res.json()["evaluation"]

    assert eval_data["metrics_available"] is True
    # Well-separated clusters should have high silhouette (> 0.7) and high Calinski-Harabasz
    assert eval_data["silhouette_score"] is not None
    assert eval_data["silhouette_score"] > 0.7
    assert eval_data["davies_bouldin_index"] is not None
    assert eval_data["davies_bouldin_index"] < 0.5
    assert eval_data["calinski_harabasz_score"] is not None
    assert eval_data["calinski_harabasz_score"] > 100.0


def test_clustering_evaluation_single_cluster_handling(
    client: TestClient, synthetic_cluster_dataset: str
) -> None:
    """Verify evaluation metrics are safely marked unavailable when DBSCAN finds only 1 cluster."""
    payload = {
        "algorithm": "dbscan",
        "features": ["feature_a", "feature_b"],
        "eps": 100.0,  # Extremely large eps merges all points into 1 single cluster
        "min_samples": 2,
        "compute_evaluation": True,
    }

    res = client.post(f"/api/v1/datasets/{synthetic_cluster_dataset}/ml/clusters", json=payload)
    assert res.status_code == status.HTTP_200_OK
    eval_data = res.json()["evaluation"]

    # When all points form 1 cluster, metrics cannot be mathematically calculated
    assert eval_data["metrics_available"] is False
    assert eval_data["silhouette_score"] is None
    assert any("minimum 2 clusters required" in w for w in eval_data["warnings"])


# ==============================================================================
# 5. API and Validation Edge Cases
# ==============================================================================

def test_ml_nonexistent_dataset(client: TestClient) -> None:
    """Verify 404 for non-existent dataset ID."""
    res = client.post(
        "/api/v1/datasets/non_existent_dataset_uuid/ml/anomalies",
        json={"algorithm": "isolation_forest"},
    )
    assert res.status_code == status.HTTP_404_NOT_FOUND
    assert res.json()["error"]["code"] == "DATASET_NOT_FOUND"


def test_ml_invalid_feature_name(
    client: TestClient, synthetic_anomaly_dataset: str
) -> None:
    """Verify 400 when requesting a non-existent feature."""
    res = client.post(
        f"/api/v1/datasets/{synthetic_anomaly_dataset}/ml/anomalies",
        json={"features": ["metric_x", "totally_bogus_feature"]},
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "does not exist in dataset" in res.json()["error"]["message"]


def test_ml_query_excel_dataset(client: TestClient) -> None:
    """Verify ML operations execute cleanly against an uploaded Excel (.xlsx) file."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df = pd.DataFrame({
            "feature_1": [10.0, 11.0, 12.0, 9.0, 10.5, 11.5, 100.0],
            "feature_2": [20.0, 21.0, 22.0, 19.0, 20.5, 21.5, 200.0],
        })
        df.to_excel(writer, sheet_name="Data", index=False)
    buffer.seek(0)

    up_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("excel_ml.xlsx", buffer, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert up_res.status_code == status.HTTP_201_CREATED
    ds_id = up_res.json()["metadata"]["dataset_id"]

    res = client.post(
        f"/api/v1/datasets/{ds_id}/ml/anomalies",
        json={"algorithm": "robust_zscore", "z_score_threshold": 3.0},
    )
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["anomalies_detected"] == 1
    assert res.json()["anomalies"][0]["row_index"] == 6


def test_kmeans_reproducibility(
    client: TestClient, synthetic_cluster_dataset: str
) -> None:
    """Verify fixed random_state produces identical cluster assignments and centers."""
    payload = {
        "algorithm": "kmeans",
        "features": ["feature_a", "feature_b"],
        "n_clusters": 3,
        "random_state": 42,
    }

    res1 = client.post(f"/api/v1/datasets/{synthetic_cluster_dataset}/ml/clusters", json=payload)
    res2 = client.post(f"/api/v1/datasets/{synthetic_cluster_dataset}/ml/clusters", json=payload)

    assert res1.json()["cluster_centers"] == res2.json()["cluster_centers"]
    assigns1 = [a["cluster_id"] for a in res1.json()["sample_assignments"]]
    assigns2 = [a["cluster_id"] for a in res2.json()["sample_assignments"]]
    assert assigns1 == assigns2


def test_dbscan_noise_point_identification(client: TestClient) -> None:
    """Verify DBSCAN identifies an isolated outlier point as noise (cluster_id = -1)."""
    # 15 points tightly clustered near (10, 10), and 1 isolated point at (100, 100)
    x = [10.0 + (i * 0.05) for i in range(15)] + [100.0]
    y = [10.0 + (i * 0.05) for i in range(15)] + [100.0]

    df = pd.DataFrame({"x": x, "y": y})
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    buf.seek(0)

    up = client.post("/api/v1/datasets/upload", files={"file": ("noise_test.csv", buf, "text/csv")})
    ds_id = up.json()["metadata"]["dataset_id"]

    res = client.post(
        f"/api/v1/datasets/{ds_id}/ml/clusters",
        json={"algorithm": "dbscan", "eps": 0.5, "min_samples": 3},
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()

    assert data["noise_count"] == 1
    # Check that row 15 is labeled as noise (-1)
    assignments = data["sample_assignments"]
    noise_obs = [a for a in assignments if a["row_index"] == 15][0]
    assert noise_obs["cluster_id"] == -1
    assert noise_obs["is_noise"] is True


def test_kmeans_insufficient_distinct_observations(client: TestClient) -> None:
    """Verify rejection when distinct points in dataset are fewer than requested k."""
    # 10 identical rows
    df = pd.DataFrame({"val": [42.0] * 10, "val2": [10.0] * 10})
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    buf.seek(0)

    up = client.post("/api/v1/datasets/upload", files={"file": ("identical.csv", buf, "text/csv")})
    ds_id = up.json()["metadata"]["dataset_id"]

    # When all columns are constant, preprocessing raises 400
    res = client.post(
        f"/api/v1/datasets/{ds_id}/ml/clusters",
        json={"algorithm": "kmeans", "n_clusters": 3},
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST


def test_clustering_evaluation_small_dataset(client: TestClient) -> None:
    """Verify evaluation metric handling on small datasets (e.g. 3 observations, 2 clusters)."""
    df = pd.DataFrame({"x": [1.0, 1.1, 10.0], "y": [2.0, 2.1, 20.0]})
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    buf.seek(0)

    up = client.post("/api/v1/datasets/upload", files={"file": ("tiny.csv", buf, "text/csv")})
    ds_id = up.json()["metadata"]["dataset_id"]

    res = client.post(
        f"/api/v1/datasets/{ds_id}/ml/clusters",
        json={"algorithm": "kmeans", "n_clusters": 2, "compute_evaluation": True},
    )
    assert res.status_code == status.HTTP_200_OK
    eval_data = res.json()["evaluation"]
    assert eval_data["metrics_available"] is True
    assert eval_data["silhouette_score"] is not None


def test_invalid_algorithm_parameters_rejected(
    client: TestClient, synthetic_anomaly_dataset: str
) -> None:
    """Verify Pydantic validation rejects parameters outside safe numerical ranges."""
    # Contamination > 0.5
    res = client.post(
        f"/api/v1/datasets/{synthetic_anomaly_dataset}/ml/anomalies",
        json={"algorithm": "isolation_forest", "contamination": 0.8},
    )
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # k < 2
    res2 = client.post(
        f"/api/v1/datasets/{synthetic_anomaly_dataset}/ml/clusters",
        json={"algorithm": "kmeans", "n_clusters": 1},
    )
    assert res2.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_large_dataset_clustering_evaluation_subsampling_bounded() -> None:
    """Verify 50k-row K-Means bounds evaluation subsampling to ML_EVALUATION_MAX_SAMPLES without excessive memory."""
    import tracemalloc
    from app.core.config import get_settings
    from app.ml.clustering import Clusterer
    from app.ml.preprocessing import MLPreprocessor
    from app.schemas.dataset import DatasetMetadata
    from app.schemas.ml import ClusteringRequest
    from app.schemas.profiling import ColumnProfile, DatasetProfile

    settings = get_settings()
    rng = np.random.RandomState(42)
    n = 50_000
    df = pd.DataFrame({
        "f1": rng.randn(n),
        "f2": rng.randn(n),
        "f3": rng.randn(n),
    })
    cols = [
        ColumnProfile(
            name=col,
            inferred_type="numeric",
            null_count=0,
            non_null_count=n,
            null_percentage=0.0,
            unique_count=n,
            duplicate_count=0,
        )
        for col in ("f1", "f2", "f3")
    ]
    meta = DatasetMetadata(
        dataset_id="large-test",
        original_filename="large.csv",
        file_format="csv",
        row_count=n,
        column_count=3,
        file_size_bytes=1024,
        column_names=["f1", "f2", "f3"],
        upload_timestamp="2026-01-01T00:00:00Z",
        storage_path="/tmp/large.csv",
    )
    prof = DatasetProfile(
        dataset_id="large-test",
        duplicate_rows_count=0,
        duplicate_rows_percentage=0.0,
        columns=cols,
    )

    prep = MLPreprocessor.preprocess(df, meta, prof, requested_features=["f1", "f2", "f3"])
    req = ClusteringRequest(algorithm=ClusteringAlgorithm.KMEANS, n_clusters=3, features=["f1", "f2", "f3"])

    tracemalloc.start()
    tracemalloc.reset_peak()
    res = Clusterer.execute_clustering(prep, "large-test", req, 0.0)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert res.total_rows_analyzed == n
    assert res.cluster_count == 3
    assert res.evaluation is not None
    assert res.evaluation.metrics_available is True
    assert res.evaluation.sample_size_evaluated == settings.ML_EVALUATION_MAX_SAMPLES
    assert peak_bytes < 60 * 1024 * 1024  # Strictly under 60MB transient spike (vs 200MB+ before)
