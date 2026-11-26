"""End-to-end integration test verifying the complete AnalytIQ investigative lifecycle through the FastAPI API.

Full Lifecycle Sequence:
1. Upload raw dataset (CSV) -> POST /api/v1/datasets/upload (201 Created)
2. Retrieve dataset profile & metadata -> GET /api/v1/datasets/{dataset_id} (200 OK)
3. Browse paginated raw data preview -> GET /api/v1/datasets/{dataset_id}/preview (200 OK)
4. Run deterministic DuckDB analytical aggregation & filter -> POST /api/v1/datasets/{dataset_id}/analyze (200 OK)
5. Run ML anomaly detection (Isolation Forest) -> POST /api/v1/datasets/{dataset_id}/ml/anomalies (200 OK)
6. Run ML unsupervised clustering (K-Means) -> POST /api/v1/datasets/{dataset_id}/ml/clusters (200 OK)
7. Submit natural language question for AI investigation planning & execution -> POST /api/v1/datasets/{dataset_id}/investigations (201 Created)
8. Inspect step-by-step DAG execution records & evidence -> GET /api/v1/investigations/{investigation_id} (200 OK)
9. Review verified empirical evidence records -> verified from investigation details
10. Read executive investigation report & findings -> GET /api/v1/investigations/{investigation_id}/report (200 OK)
11. Clean up and delete dataset, verifying resource isolation -> DELETE /api/v1/datasets/{dataset_id} (200 OK)
"""

import io
import pytest
import numpy as np
import pandas as pd
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient

from app.api.v1.endpoints.planning import get_investigation_planner
from app.schemas.planning import (
    ExecutionEngine,
    IntentCategory,
    InvestigationPlan,
    LLMMetadata,
    PlanOperationType,
    PlanStep,
    PlanningResponse,
    SemanticColumnMapping,
)


def create_retail_sales_csv() -> bytes:
    """Generate realistic sales dataset for full integration test."""
    np.random.seed(42)
    n = 200
    dates = pd.date_range("2023-01-01", periods=n, freq="D").strftime("%Y-%m-%d")
    regions = np.random.choice(["North", "South", "East", "West"], size=n)
    categories = np.random.choice(["Technology", "Furniture", "Office Supplies"], size=n)
    sales = np.random.uniform(50.0, 1000.0, size=n).round(2)
    profit = (sales * np.random.uniform(0.1, 0.4, size=n)).round(2)

    df = pd.DataFrame({
        "order_date": dates,
        "region": regions,
        "category": categories,
        "sales": sales,
        "profit": profit,
    })
    return df.to_csv(index=False).encode("utf-8")


def test_full_investigative_lifecycle_e2e(client: TestClient, monkeypatch):
    """Execute complete 11-step analytical and investigative lifecycle end-to-end."""
    
    # ------------------------------------------------------------------------
    # STEP 1: Upload raw dataset
    # ------------------------------------------------------------------------
    csv_bytes = create_retail_sales_csv()
    upload_resp = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("retail_sales.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert upload_resp.status_code == 201, upload_resp.text
    dataset_detail = upload_resp.json()
    dataset_id = dataset_detail["metadata"]["dataset_id"]
    assert dataset_id is not None
    assert dataset_detail["metadata"]["row_count"] == 200
    assert dataset_detail["metadata"]["column_count"] == 5

    # ------------------------------------------------------------------------
    # STEP 2: Retrieve dataset details & profile
    # ------------------------------------------------------------------------
    profile_resp = client.get(f"/api/v1/datasets/{dataset_id}")
    assert profile_resp.status_code == 200
    profile_data = profile_resp.json()
    assert len(profile_data["profile"]["columns"]) == 5
    col_names = [c["name"] for c in profile_data["profile"]["columns"]]
    assert "sales" in col_names
    assert "profit" in col_names

    # ------------------------------------------------------------------------
    # STEP 3: Browse paginated raw data preview
    # ------------------------------------------------------------------------
    preview_resp = client.get(f"/api/v1/datasets/{dataset_id}/preview?limit=10&offset=0")
    assert preview_resp.status_code == 200
    preview_data = preview_resp.json()
    assert preview_data["total_rows"] == 200
    assert len(preview_data["rows"]) == 10
    assert preview_data["limit"] == 10

    # ------------------------------------------------------------------------
    # STEP 4: Run deterministic DuckDB analytical aggregation & filter
    # ------------------------------------------------------------------------
    analytics_payload = {
        "group_by": ["category"],
        "aggregations": [
            {"column": "sales", "function": "sum", "alias": "total_sales"},
            {"column": "profit", "function": "average", "alias": "avg_profit"},
        ],
        "filters": [
            {"column": "sales", "operator": "greater_than", "value": 100.0}
        ],
        "limit": 10,
    }
    analytics_resp = client.post(f"/api/v1/datasets/{dataset_id}/analyze", json=analytics_payload)
    assert analytics_resp.status_code == 200, analytics_resp.text
    analytics_res = analytics_resp.json()
    assert analytics_res["returned_rows"] > 0
    assert "total_sales" in analytics_res["result_rows"][0]

    # ------------------------------------------------------------------------
    # STEP 5: Run ML anomaly detection (Isolation Forest)
    # ------------------------------------------------------------------------
    anomaly_payload = {
        "algorithm": "isolation_forest",
        "features": ["sales", "profit"],
        "contamination": 0.05,
    }
    anomaly_resp = client.post(f"/api/v1/datasets/{dataset_id}/ml/anomalies", json=anomaly_payload)
    assert anomaly_resp.status_code == 200, anomaly_resp.text
    anomaly_res = anomaly_resp.json()
    assert anomaly_res["algorithm"] == "isolation_forest"
    assert anomaly_res["anomalies_detected"] > 0

    # ------------------------------------------------------------------------
    # STEP 6: Run ML unsupervised clustering (K-Means)
    # ------------------------------------------------------------------------
    clustering_payload = {
        "algorithm": "kmeans",
        "features": ["sales", "profit"],
        "n_clusters": 3,
        "scaling": "robust",
    }
    clustering_resp = client.post(f"/api/v1/datasets/{dataset_id}/ml/clusters", json=clustering_payload)
    assert clustering_resp.status_code == 200, clustering_resp.text
    clustering_res = clustering_resp.json()
    assert clustering_res["cluster_count"] == 3
    assert len(clustering_res["clusters"]) == 3

    # ------------------------------------------------------------------------
    # STEP 7: Submit AI investigation planning & execution
    # ------------------------------------------------------------------------
    mock_plan = InvestigationPlan(
        plan_id="plan_e2e_01",
        dataset_id=dataset_id,
        original_question="Why did sales drop in the East region?",
        intent=IntentCategory.TREND_ANALYSIS,
        confidence=0.92,
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_01",
                description="Sum total sales grouped by region",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={
                    "function": "sum",
                    "column": "sales",
                    "group_by": ["region"],
                },
                depends_on=[],
                expected_output="Total sales per region",
            ),
        ],
        mapped_metrics=[
            SemanticColumnMapping(
                user_term="sales",
                mapped_column="sales",
                confidence=1.0,
                reasoning="Exact column match",
            ),
        ],
        mapped_dimensions=[
            SemanticColumnMapping(
                user_term="region",
                mapped_column="region",
                confidence=1.0,
                reasoning="Exact column match",
            ),
        ],
    )

    from app.main import app
    planner = app.dependency_overrides[get_investigation_planner]()
    from app.schemas.planning import PlanValidationResult
    monkeypatch.setattr(planner, "generate_plan", AsyncMock(return_value=PlanningResponse(
        dataset_id=dataset_id,
        question="Why did sales drop in the East region?",
        plan=mock_plan,
        validation=PlanValidationResult(valid=True, errors=[], warnings=[]),
        llm_metadata=LLMMetadata(model="llama-3.3-70b", latency_seconds=0.045),
    )))

    start_resp = client.post(
        f"/api/v1/datasets/{dataset_id}/investigations",
        json={"question": "Why did sales drop in the East region?"},
    )
    assert start_resp.status_code == 201, start_resp.text
    inv_data = start_resp.json()
    investigation_id = inv_data["investigation"]["investigation_id"]
    assert investigation_id is not None
    assert inv_data["investigation"]["status"] == "completed"

    # ------------------------------------------------------------------------
    # STEP 8: Inspect step execution records & evidence
    # ------------------------------------------------------------------------
    detail_resp = client.get(f"/api/v1/investigations/{investigation_id}")
    assert detail_resp.status_code == 200
    detail_data = detail_resp.json()["investigation"]
    assert len(detail_data["step_records"]) == 1
    assert detail_data["step_records"][0]["status"] == "completed"

    # ------------------------------------------------------------------------
    # STEP 9: Review verified empirical evidence records
    # ------------------------------------------------------------------------
    assert len(detail_data["evidence"]) >= 1
    assert detail_data["evidence"][0]["step_id"] == "step_01"

    # ------------------------------------------------------------------------
    # STEP 10: Read executive investigation report & findings
    # ------------------------------------------------------------------------
    report_resp = client.get(f"/api/v1/investigations/{investigation_id}/report")
    assert report_resp.status_code == 200
    report_data = report_resp.json()["report"]
    assert report_data["investigation_id"] == investigation_id
    assert report_data["executive_summary"] is not None
    assert len(report_data["key_findings"]) >= 1

    # ------------------------------------------------------------------------
    # STEP 11: Clean up and delete dataset
    # ------------------------------------------------------------------------
    delete_resp = client.delete(f"/api/v1/datasets/{dataset_id}")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["success"] is True

    # Confirm dataset is gone
    get_resp = client.get(f"/api/v1/datasets/{dataset_id}")
    assert get_resp.status_code == 404
