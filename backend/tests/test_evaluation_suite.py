"""Comprehensive analytical correctness and evaluation test suite.

Evaluates data profiling, analytical execution, ML models, and investigation verification
against synthetic datasets with defined ground-truth expectations and mathematical invariants.
"""

import io
import math
import numpy as np
import pandas as pd
import pytest
from app.analytics.engine import AnalyticsEngine
from app.core.exceptions import (
    InvestigationValidationException,
    MLValidationException,
    QueryValidationException,
)
from app.ingestion.metadata_store import LocalMetadataStore
from app.ingestion.storage import LocalFileStorage
from app.investigation.dependency_resolver import DependencyResolver
from app.investigation.finding_generator import FindingGenerator
from app.investigation.finding_verifier import FindingVerifier
from app.investigation.orchestrator import InvestigationOrchestrator
from app.ml.anomaly_detection import AnomalyDetector
from app.ml.clustering import Clusterer
from app.ml.engine import MLEngine
from app.ml.preprocessing import MLPreprocessor
from app.profiling.profiler import profile_dataset
from app.schemas.analytics import (
    AggregationClause,
    AggregationFunction,
    AnalyticsRequest,
    CorrelationRequest,
    FilterClause,
    FilterOperator,
    GroupRanking,
    SortClause,
    StatisticalComparisonRequest,
    TimeDimension,
    TimeInterval,
)
from app.schemas.ml import (
    AnomalyAlgorithm,
    AnomalyDetectionRequest,
    ClusteringAlgorithm,
    ClusteringRequest,
    ScalingMethod,
)
from app.schemas.dataset import DatasetMetadata
from app.schemas.investigation import EvidenceRecord, FindingCategory, FindingRecord, VerificationStatus
from app.schemas.planning import InvestigationPlan, PlanStep


# ============================================================================
# 1. Data Profiling Evaluation
# ============================================================================

def test_profiling_ground_truth_evaluation(tmp_path):
    """Verify data profiling against synthetic dataset with exact ground truth metrics."""
    # Construct synthetic ground truth
    n_unique = 100
    n_dupes = 5

    np.random.seed(42)
    ids = list(range(1, n_unique + 1))
    dates = pd.date_range("2023-01-01", periods=n_unique, freq="D").strftime("%Y-%m-%d").tolist()
    
    # Exactly 15 null values in 100 rows
    nums = [float(i * 10) for i in range(n_unique)]
    for null_idx in range(15):
        nums[null_idx] = np.nan

    cats = ["Category_A"] * 50 + ["Category_B"] * 30 + ["Category_C"] * 20
    bools = [True] * 60 + [False] * 40

    df_unique = pd.DataFrame({
        "row_id": ids,
        "event_date": dates,
        "amount": nums,
        "category": cats,
        "is_active": bools,
    })

    # Append 5 duplicate rows
    dupes = df_unique.iloc[:n_dupes].copy()
    df = pd.concat([df_unique, dupes], ignore_index=True)

    profile = profile_dataset("eval_ds_01", df)

    # 1. Check duplicate detection
    assert profile.duplicate_rows_count == 5
    expected_dupe_pct = (5 / 105) * 100
    assert math.isclose(profile.duplicate_rows_percentage, expected_dupe_pct, abs_tol=0.01)

    col_map = {c.name: c for c in profile.columns}

    # 2. Check identifier detection on row_id
    assert col_map["row_id"].candidate_identifier is True
    assert col_map["row_id"].unique_count == 100
    assert col_map["row_id"].null_count == 0

    # 3. Check datetime detection on event_date
    assert col_map["event_date"].candidate_datetime is True
    assert col_map["event_date"].inferred_type == "datetime"

    # 4. Check null stats and distribution on amount (15 nulls in unique + 5 in dupes = 20 nulls)
    # The first 5 rows had nulls, which were duplicated in the 5 dupes
    assert col_map["amount"].null_count == 20
    assert col_map["amount"].inferred_type == "numeric"
    assert col_map["amount"].numeric_summary is not None

    valid_amounts = [x for x in df["amount"] if not pd.isna(x)]
    assert math.isclose(col_map["amount"].numeric_summary.mean, np.mean(valid_amounts), abs_tol=0.01)
    assert math.isclose(col_map["amount"].numeric_summary.median, np.median(valid_amounts), abs_tol=0.01)
    assert math.isclose(col_map["amount"].numeric_summary.min, min(valid_amounts), abs_tol=0.01)
    assert math.isclose(col_map["amount"].numeric_summary.max, max(valid_amounts), abs_tol=0.01)

    # 5. Check categorical distribution on category
    assert col_map["category"].inferred_type == "categorical"
    assert col_map["category"].categorical_summary is not None
    top_vals = {v.value: v.count for v in col_map["category"].categorical_summary.top_values}
    # Category_A had 50 + 5 dupes = 55
    assert top_vals["Category_A"] == 55
    assert top_vals["Category_B"] == 30
    assert top_vals["Category_C"] == 20


# ============================================================================
# 2. Analytical Engine Evaluation
# ============================================================================

def test_analytics_engine_mathematical_invariants(tmp_path):
    """Verify DuckDB analytical engine against exact expected calculations."""
    storage = LocalFileStorage(tmp_path / "data")
    meta_store = LocalMetadataStore(tmp_path / "meta")
    engine = AnalyticsEngine(storage=storage, metadata_store=meta_store)

    # Build test dataframe
    dates = ["2023-01-15", "2023-01-20", "2023-02-10", "2023-02-25", "2023-03-05"] * 20
    categories = ["Alpha", "Beta"] * 50
    # Values: Alpha gets 10.0, Beta gets 20.0
    values = [10.0 if c == "Alpha" else 20.0 for c in categories]
    # Invariant: x and y have exact linear correlation y = 2x + 5
    x_vals = [float(i) for i in range(100)]
    y_vals = [2.0 * x + 5.0 for x in x_vals]

    df = pd.DataFrame({
        "order_date": dates,
        "cohort": categories,
        "amount": values,
        "metric_x": x_vals,
        "metric_y": y_vals,
    })

    dataset_id = "eval_analytics_ds"
    csv_path = tmp_path / "test.csv"
    df.to_csv(csv_path, index=False)
    storage.save_file(dataset_id, csv_path, "csv")

    meta = DatasetMetadata(
        dataset_id=dataset_id,
        original_filename="test.csv",
        file_format="csv",
        file_size_bytes=csv_path.stat().st_size,
        upload_timestamp="2023-01-01T00:00:00Z",
        row_count=100,
        column_count=5,
    )
    profile = profile_dataset(dataset_id, df)
    meta_store.save(meta, profile)

    # 1. Test Aggregation & Grouping
    req_agg = AnalyticsRequest(
        group_by=["cohort"],
        aggregations=[
            AggregationClause(function=AggregationFunction.SUM, column="amount", alias="sum_amount"),
            AggregationClause(function=AggregationFunction.AVERAGE, column="amount", alias="avg_amount"),
            AggregationClause(function=AggregationFunction.COUNT, column=None, alias="row_count"),
        ],
        sort_by=[SortClause(column="cohort", direction="asc")],
    )
    res_agg = engine.execute(dataset_id, req_agg)
    assert res_agg.returned_rows == 2
    rows_by_cohort = {r["cohort"]: r for r in res_agg.result_rows}
    # Alpha has 50 rows * 10 = 500
    assert math.isclose(rows_by_cohort["Alpha"]["sum_amount"], 500.0)
    assert math.isclose(rows_by_cohort["Alpha"]["avg_amount"], 10.0)
    assert rows_by_cohort["Alpha"]["row_count"] == 50
    # Beta has 50 rows * 20 = 1000
    assert math.isclose(rows_by_cohort["Beta"]["sum_amount"], 1000.0)
    assert math.isclose(rows_by_cohort["Beta"]["avg_amount"], 20.0)
    assert rows_by_cohort["Beta"]["row_count"] == 50

    # 2. Test Filtering: Amount > 15 should return only Beta rows (50 rows)
    req_flt = AnalyticsRequest(
        filters=[FilterClause(column="amount", operator=FilterOperator.GREATER_THAN, value=15.0)],
        aggregations=[AggregationClause(function=AggregationFunction.COUNT, column=None, alias="cnt")],
    )
    res_flt = engine.execute(dataset_id, req_flt)
    assert res_flt.result_rows[0]["cnt"] == 50

    # 3. Test Time-Series Aggregation (Monthly)
    req_ts = AnalyticsRequest(
        time_dimension=TimeDimension(column="order_date", interval=TimeInterval.MONTHLY, alias="month_period"),
        aggregations=[AggregationClause(function=AggregationFunction.COUNT, column=None, alias="orders")],
    )
    res_ts = engine.execute(dataset_id, req_ts)
    assert res_ts.returned_rows == 3  # Jan, Feb, Mar

    # 4. Test Pearson Correlation: y = 2x + 5 must produce coefficient = 1.0, p < 0.0001
    req_corr = AnalyticsRequest(
        correlation=CorrelationRequest(x_column="metric_x", y_column="metric_y", method="pearson")
    )
    res_corr = engine.execute(dataset_id, req_corr)
    assert res_corr.statistics is not None
    assert math.isclose(res_corr.statistics.coefficient, 1.0, abs_tol=1e-5)
    assert res_corr.statistics.p_value < 0.0001
    assert "causation" in res_corr.statistics.interpretation.lower()

    # 5. Test Statistical Comparison (Two-Sample t-test): Alpha (mean=10) vs Beta (mean=20)
    req_comp = AnalyticsRequest(
        comparison=StatisticalComparisonRequest(metric_column="amount", group_column="cohort")
    )
    res_comp = engine.execute(dataset_id, req_comp)
    assert res_comp.statistics is not None
    assert res_comp.statistics.analysis_type == "group_comparison"


# ============================================================================
# 3. Machine Learning Engine Evaluation
# ============================================================================

def test_ml_anomaly_detection_synthetic_injection(tmp_path):
    """Verify Isolation Forest & Robust Z-score detect known injected extreme outliers."""
    np.random.seed(42)
    # 95 normal observations around mean=10, std=1
    normal_x = np.random.normal(loc=10.0, scale=1.0, size=95)
    normal_y = np.random.normal(loc=10.0, scale=1.0, size=95)

    # 5 injected extreme outliers (> 50.0)
    outlier_x = [60.0, 75.0, 80.0, 90.0, 100.0]
    outlier_y = [60.0, 75.0, 80.0, 90.0, 100.0]

    all_x = np.concatenate([normal_x, outlier_x])
    all_y = np.concatenate([normal_y, outlier_y])

    df = pd.DataFrame({"feat_a": all_x, "feat_b": all_y})
    injected_indices = {95, 96, 97, 98, 99}

    storage = LocalFileStorage(tmp_path / "data")
    meta_store = LocalMetadataStore(tmp_path / "meta")
    ml_engine = MLEngine(storage=storage, metadata_store=meta_store)

    dataset_id = "eval_ml_ds"
    csv_path = tmp_path / "ml.csv"
    df.to_csv(csv_path, index=False)
    storage.save_file(dataset_id, csv_path, "csv")

    meta = DatasetMetadata(
        dataset_id=dataset_id,
        original_filename="ml.csv",
        file_format="csv",
        file_size_bytes=csv_path.stat().st_size,
        upload_timestamp="2023-01-01T00:00:00Z",
        row_count=100,
        column_count=2,
    )
    profile = profile_dataset(dataset_id, df)
    meta_store.save(meta, profile)

    # 1. Isolation Forest
    req_if = AnomalyDetectionRequest(
        algorithm=AnomalyAlgorithm.ISOLATION_FOREST,
        features=["feat_a", "feat_b"],
        contamination=0.05,
        n_estimators=100,
        scaling=ScalingMethod.ROBUST,
    )
    res_if = ml_engine.detect_anomalies(dataset_id, req_if)
    assert res_if.anomalies_detected >= 5
    detected_indices = {a.row_index for a in res_if.anomalies}
    assert injected_indices.issubset(detected_indices)

    # 2. Robust Z-score
    req_z = AnomalyDetectionRequest(
        algorithm=AnomalyAlgorithm.ROBUST_ZSCORE,
        features=["feat_a", "feat_b"],
        z_score_threshold=3.5,
        scaling=ScalingMethod.ROBUST,
    )
    res_z = ml_engine.detect_anomalies(dataset_id, req_z)
    detected_z_indices = {a.row_index for a in res_z.anomalies}
    assert injected_indices.issubset(detected_z_indices)


def test_ml_clustering_separated_groups_evaluation(tmp_path):
    """Verify K-Means accurately recovers 3 well-separated synthetic Gaussian clusters."""
    np.random.seed(42)
    # 3 clusters at centers 0, 100, 200
    c1 = np.random.normal(loc=0.0, scale=2.0, size=(40, 2))
    c2 = np.random.normal(loc=100.0, scale=2.0, size=(40, 2))
    c3 = np.random.normal(loc=200.0, scale=2.0, size=(40, 2))

    data = np.vstack([c1, c2, c3])
    df = pd.DataFrame(data, columns=["x", "y"])

    storage = LocalFileStorage(tmp_path / "data")
    meta_store = LocalMetadataStore(tmp_path / "meta")
    ml_engine = MLEngine(storage=storage, metadata_store=meta_store)

    dataset_id = "eval_cluster_ds"
    csv_path = tmp_path / "cluster.csv"
    df.to_csv(csv_path, index=False)
    storage.save_file(dataset_id, csv_path, "csv")

    meta = DatasetMetadata(
        dataset_id=dataset_id,
        original_filename="cluster.csv",
        file_format="csv",
        file_size_bytes=csv_path.stat().st_size,
        upload_timestamp="2023-01-01T00:00:00Z",
        row_count=120,
        column_count=2,
    )
    profile = profile_dataset(dataset_id, df)
    meta_store.save(meta, profile)

    req_km = ClusteringRequest(
        algorithm=ClusteringAlgorithm.KMEANS,
        features=["x", "y"],
        k=3,
        scaling=ScalingMethod.STANDARD,
        compute_evaluation=True,
    )
    res_km = ml_engine.cluster(dataset_id, req_km)

    assert res_km.cluster_count == 3
    assert res_km.evaluation is not None
    assert res_km.evaluation.metrics_available is True
    # Silhouette score must be exceptionally high for well-separated clusters (> 0.85)
    assert res_km.evaluation.silhouette_score > 0.85
    # Davies-Bouldin index should be very low (< 0.40)
    assert res_km.evaluation.davies_bouldin_index < 0.40


def test_ml_clustering_degenerate_dataset_graceful_handling(tmp_path):
    """Verify clustering on degenerate constant values returns controlled result with warnings."""
    # Degenerate dataset where all values are identical (0 variance)
    df = pd.DataFrame({"x": [5.0] * 50, "y": [5.0] * 50})

    storage = LocalFileStorage(tmp_path / "data")
    meta_store = LocalMetadataStore(tmp_path / "meta")
    ml_engine = MLEngine(storage=storage, metadata_store=meta_store)

    dataset_id = "eval_degenerate_ds"
    csv_path = tmp_path / "degen.csv"
    df.to_csv(csv_path, index=False)
    storage.save_file(dataset_id, csv_path, "csv")

    meta = DatasetMetadata(
        dataset_id=dataset_id,
        original_filename="degen.csv",
        file_format="csv",
        file_size_bytes=csv_path.stat().st_size,
        upload_timestamp="2023-01-01T00:00:00Z",
        row_count=50,
        column_count=2,
    )
    profile = profile_dataset(dataset_id, df)
    meta_store.save(meta, profile)

    req_km = ClusteringRequest(
        algorithm=ClusteringAlgorithm.KMEANS,
        features=["x", "y"],
        k=2,
        scaling=ScalingMethod.NONE,
        compute_evaluation=True,
    )
    with pytest.raises(MLValidationException, match="constant"):
        ml_engine.cluster(dataset_id, req_km)


# ============================================================================
# 4. Investigation Engine & Verification Safeguards
# ============================================================================

def test_investigation_dag_dependency_cycle_detection():
    """Verify DependencyResolver rejects cyclical dependencies with CycleDetectedException."""
    steps = [
        PlanStep(
            step_number=1,
            step_id="step_a",
            description="Step A",
            operation_type="filter",
            target_engine="duckdb",
            parameters={},
            depends_on=["step_b"],  # A depends on B
            expected_output="A",
        ),
        PlanStep(
            step_number=2,
            step_id="step_b",
            description="Step B",
            operation_type="aggregate",
            target_engine="duckdb",
            parameters={},
            depends_on=["step_a"],  # B depends on A -> Cycle!
            expected_output="B",
        ),
    ]

    resolver = DependencyResolver()
    with pytest.raises(InvestigationValidationException, match="Circular dependency"):
        resolver.resolve_execution_order(steps)


def test_finding_verifier_non_causal_downgrade_safeguard():
    """Verify FindingVerifier automatically downgrades causal assertions to partially_verified."""
    verifier = FindingVerifier()

    evidence = [
        EvidenceRecord(
            evidence_id="ev_01",
            investigation_id="inv_01",
            step_id="step_corr",
            operation_type="correlate",
            source_dataset_id="ds_01",
            sample_size=1000,
            referenced_columns=["ad_spend", "conversions"],
            applied_filters=[],
            aggregations_and_groupings={},
            result_summary={"coefficient": 0.88, "p_value": 0.0001},
            execution_timestamp="2023-01-01T00:00:00Z",
            execution_duration_ms=10.0,
            warnings=[],
            result_provenance="duckdb_analytics",
        )
    ]

    # Finding uses explicit causal claim keyword "caused"
    causal_finding = FindingRecord(
        finding_id="fnd_causal",
        title="Ad spend caused higher conversions",
        description="Increased advertising caused an 88% surge in conversions.",
        category=FindingCategory.STATISTICAL_RELATIONSHIP,
        supporting_evidence_ids=["ev_01"],
        relevant_metrics=["ad_spend", "conversions"],
        confidence_score=0.90,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    verified_list = verifier.verify_findings([causal_finding], evidence, investigation_id="inv_01")
    assert len(verified_list) == 1
    # Must be downgraded from VERIFIED to PARTIALLY_VERIFIED
    assert verified_list[0].verification_status == VerificationStatus.PARTIALLY_VERIFIED
    assert any("causation" in lim.lower() or "causal" in lim.lower() for lim in verified_list[0].limitations)


def test_finding_verifier_missing_evidence_unverified():
    """Verify FindingVerifier marks findings without supporting evidence as rejected/unverified."""
    verifier = FindingVerifier()

    unsupported_finding = FindingRecord(
        finding_id="fnd_ghost",
        title="Ghost observation",
        description="A claim with no evidence backing it up.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["nonexistent_ev_id"],
        relevant_metrics=[],
        confidence_score=0.95,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    verified_list = verifier.verify_findings([unsupported_finding], evidence_list=[], investigation_id="inv_01")
    assert len(verified_list) == 1
    assert verified_list[0].verification_status == VerificationStatus.REJECTED
