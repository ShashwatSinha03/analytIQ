"""Comprehensive unit and API tests for Sprint 5: Autonomous Investigation & Verification."""

from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.core.exceptions import (
    InvestigationNotFoundException,
    InvestigationValidationException,
)
from app.investigation.context_manager import ExecutionContextManager
from app.investigation.dependency_resolver import DependencyResolver
from app.investigation.evidence_collector import EvidenceCollector
from app.investigation.executor import StepExecutor
from app.investigation.finding_generator import FindingGenerator
from app.investigation.finding_verifier import FindingVerifier
from app.investigation.orchestrator import InvestigationOrchestrator
from app.investigation.report_builder import ReportBuilder
from app.investigation.storage import LocalInvestigationStore
from app.llm.client import GroqClient, LLMResult
from app.schemas.dataset import DatasetMetadata
from app.schemas.investigation import (
    EvidenceRecord,
    FindingCategory,
    FindingRecord,
    InvestigationRecord,
    InvestigationStatus,
    StepExecutionRecord,
    StepExecutionStatus,
    VerificationStatus,
)
from app.schemas.planning import (
    AssumptionCategory,
    ExecutionEngine,
    IntentCategory,
    InvestigationPlan,
    LLMMetadata,
    PlanAssumption,
    PlanOperationType,
    PlanStep,
    SemanticColumnMapping,
)
from app.schemas.profiling import ColumnProfile, NumericSummary


class MockGroqClient(GroqClient):
    """Mock GroqClient returning predetermined responses or raising exceptions."""

    def __init__(self, responses: Optional[List[Any]] = None):
        super().__init__()
        self.responses = responses or []
        self.call_history: List[Dict[str, Any]] = []

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        response_format: Optional[Dict[str, str]] = None,
    ) -> LLMResult:
        self.call_history.append({"messages": messages, "temperature": temperature})
        if not self.responses:
            raise RuntimeError("MockGroqClient ran out of queued responses.")

        next_resp = self.responses.pop(0)
        if isinstance(next_resp, Exception):
            raise next_resp

        if isinstance(next_resp, str):
            clean = self._clean_json_markdown(next_resp)
            parsed = json.loads(clean) if response_format else None
            return LLMResult(
                content=next_resp,
                metadata=LLMMetadata(model="mock-groq", prompt_tokens=100, completion_tokens=50, total_tokens=150, latency_seconds=0.1),
                parsed_json=parsed,
            )

        if isinstance(next_resp, dict):
            content = json.dumps(next_resp)
            return LLMResult(
                content=content,
                metadata=LLMMetadata(model="mock-groq", prompt_tokens=100, completion_tokens=50, total_tokens=150, latency_seconds=0.1),
                parsed_json=next_resp,
            )

        raise TypeError(f"Unsupported mock response: {type(next_resp)}")


@pytest.fixture
def sample_dataset(client: TestClient) -> str:
    """Upload a sales dataset with date, revenue, cost, category, and region."""
    csv_content = (
        "order_id,order_date,revenue,cost,category,region\n"
        "1,2026-08-01,100,50,Electronics,North\n"
        "2,2026-08-15,150,70,Electronics,North\n"
        "3,2026-09-01,80,40,Electronics,North\n"
        "4,2026-09-15,120,60,Apparel,South\n"
        "5,2026-09-20,10,5,Apparel,South\n"
        "6,2026-09-25,95,45,Home,West\n"
    )
    res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("sales_q3.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


# ==============================================================================
# 1. Dependency Resolution & Topological Ordering Tests
# ==============================================================================

def test_dependency_resolver_topological_sort():
    steps = [
        PlanStep(
            step_number=1,
            step_id="step_3",
            description="Third step",
            operation_type=PlanOperationType.COMPARE,
            target_engine=ExecutionEngine.DUCKDB,
            parameters={"metric_column": "revenue", "group_column": "category"},
            depends_on=["step_1"],
            expected_output="Out3",
        ),
        PlanStep(
            step_number=2,
            step_id="step_1",
            description="First step",
            operation_type=PlanOperationType.TIME_SERIES,
            target_engine=ExecutionEngine.DUCKDB,
            parameters={"date_column": "order_date", "metric_column": "revenue", "interval": "monthly"},
            depends_on=[],
            expected_output="Out1",
        ),
        PlanStep(
            step_number=3,
            step_id="step_2",
            description="Second step",
            operation_type=PlanOperationType.FILTER,
            target_engine=ExecutionEngine.DUCKDB,
            parameters={"column": "category", "operator": "equals", "value": "Electronics"},
            depends_on=["step_1"],
            expected_output="Out2",
        ),
    ]

    ordered = DependencyResolver.resolve_execution_order(steps)
    ordered_ids = [s.step_id for s in ordered]
    assert ordered_ids[0] == "step_1"
    assert "step_2" in ordered_ids[1:]
    assert "step_3" in ordered_ids[1:]


def test_dependency_resolver_rejects_circular_dependency():
    steps = [
        PlanStep(
            step_number=1,
            step_id="step_1",
            description="Step 1",
            operation_type=PlanOperationType.AGGREGATE,
            target_engine=ExecutionEngine.DUCKDB,
            parameters={"function": "sum", "column": "revenue"},
            depends_on=["step_2"],
            expected_output="Out",
        ),
        PlanStep(
            step_number=2,
            step_id="step_2",
            description="Step 2",
            operation_type=PlanOperationType.AGGREGATE,
            target_engine=ExecutionEngine.DUCKDB,
            parameters={"function": "sum", "column": "revenue"},
            depends_on=["step_1"],
            expected_output="Out",
        ),
    ]

    with pytest.raises(InvestigationValidationException) as exc_info:
        DependencyResolver.resolve_execution_order(steps)
    assert "Circular dependency" in str(exc_info.value)


def test_dependency_resolver_rejects_missing_dependency():
    steps = [
        PlanStep(
            step_number=1,
            step_id="step_1",
            description="Step 1",
            operation_type=PlanOperationType.AGGREGATE,
            target_engine=ExecutionEngine.DUCKDB,
            parameters={"function": "sum", "column": "revenue"},
            depends_on=["nonexistent_step"],
            expected_output="Out",
        )
    ]

    with pytest.raises(InvestigationValidationException) as exc_info:
        DependencyResolver.resolve_execution_order(steps)
    assert "nonexistent step" in str(exc_info.value)


# ==============================================================================
# 2. Evidence Collector & Finding Generation Tests
# ==============================================================================

def test_evidence_collector_bounds_result_size():
    ev = EvidenceRecord(
        evidence_id="ev_1",
        investigation_id="inv_1",
        step_id="step_1",
        operation_type="time_series",
        source_dataset_id="ds_1",
        referenced_columns=["revenue", "order_date"],
        applied_filters=[],
        aggregations_and_groupings={},
        result_summary={
            "time_series_points": [
                {"period": "2026-08", "value": 250.0},
                {"period": "2026-09", "value": 205.0},
            ]
        },
        sample_size=6,
        execution_timestamp="2026-09-01T12:00:00Z",
        execution_duration_ms=15.2,
        warnings=[],
        result_provenance="duckdb_analytics",
    )

    findings = FindingGenerator.generate_findings([ev])
    assert len(findings) == 1
    f = findings[0]
    assert f.category == FindingCategory.DIRECT_OBSERVATION
    assert "decreased by 18.0%" in f.title.lower()
    assert f.supporting_evidence_ids == ["ev_1"]


def test_finding_generator_correlation_non_causal_limitation():
    ev = EvidenceRecord(
        evidence_id="ev_corr",
        investigation_id="inv_1",
        step_id="step_corr",
        operation_type="correlate",
        source_dataset_id="ds_1",
        referenced_columns=["revenue", "cost"],
        applied_filters=[],
        aggregations_and_groupings={},
        result_summary={"statistics": {"coefficient": 0.88, "p_value": 0.002, "method": "pearson"}},
        sample_size=100,
        execution_timestamp="2026-09-01T12:00:00Z",
        execution_duration_ms=5.0,
        warnings=[],
        result_provenance="scipy_correlation",
    )

    findings = FindingGenerator.generate_findings([ev])
    assert len(findings) == 1
    f = findings[0]
    assert f.category == FindingCategory.STATISTICAL_RELATIONSHIP
    assert "strong positive correlation" in f.title.lower()
    assert any("does not imply causation" in lim.lower() for lim in f.limitations)


# ==============================================================================
# 3. Finding Verifier Tests
# ==============================================================================

def test_finding_verifier_accepts_valid_finding():
    ev = EvidenceRecord(
        evidence_id="ev_1",
        investigation_id="inv_1",
        step_id="step_1",
        operation_type="time_series",
        source_dataset_id="ds_1",
        referenced_columns=["revenue"],
        applied_filters=[],
        aggregations_and_groupings={},
        result_summary={
            "time_series_points": [
                {"period": "2026-08", "value": 100.0},
                {"period": "2026-09", "value": 80.0},
            ]
        },
        sample_size=10,
        execution_timestamp="2026-09-01T12:00:00Z",
        execution_duration_ms=10.0,
        warnings=[],
        result_provenance="duckdb_analytics",
    )

    finding = FindingRecord(
        finding_id="f_1",
        title="Metric decreased by 20.0% in 2026-09",
        description="Value decreased from 100.0 to 80.0 representing 20.0% change.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev_1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    verified = FindingVerifier.verify_findings([finding], [ev], "inv_1")
    assert len(verified) == 1
    assert verified[0].verification_status == VerificationStatus.VERIFIED


def test_finding_verifier_rejects_incorrect_percentage():
    ev = EvidenceRecord(
        evidence_id="ev_1",
        investigation_id="inv_1",
        step_id="step_1",
        operation_type="time_series",
        source_dataset_id="ds_1",
        referenced_columns=["revenue"],
        applied_filters=[],
        aggregations_and_groupings={},
        result_summary={
            "time_series_points": [
                {"period": "2026-08", "value": 100.0},
                {"period": "2026-09", "value": 80.0},
            ]
        },
        sample_size=10,
        execution_timestamp="2026-09-01T12:00:00Z",
        execution_duration_ms=10.0,
        warnings=[],
        result_provenance="duckdb_analytics",
    )

    # Claim says 50% when actual is 20%
    finding = FindingRecord(
        finding_id="f_bad",
        title="Metric decreased by 50.0% in 2026-09",
        description="Value dropped by 50.0%.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev_1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    verified = FindingVerifier.verify_findings([finding], [ev], "inv_1")
    assert len(verified) == 1
    assert verified[0].verification_status == VerificationStatus.REJECTED
    assert "does not match mathematical evidence" in verified[0].verification_notes


def test_finding_verifier_downgrades_causal_overstatement():
    ev = EvidenceRecord(
        evidence_id="ev_corr",
        investigation_id="inv_1",
        step_id="step_1",
        operation_type="correlate",
        source_dataset_id="ds_1",
        referenced_columns=["revenue", "cost"],
        applied_filters=[],
        aggregations_and_groupings={},
        result_summary={"statistics": {"coefficient": 0.9, "p_value": 0.001}},
        sample_size=50,
        execution_timestamp="2026-09-01T12:00:00Z",
        execution_duration_ms=5.0,
        warnings=[],
        result_provenance="scipy_correlation",
    )

    # Finding overstates with causal language "cost caused revenue to decline"
    finding = FindingRecord(
        finding_id="f_causal",
        title="Higher cost caused revenue to increase",
        description="Cost drives revenue growth strongly.",
        category=FindingCategory.STATISTICAL_RELATIONSHIP,
        supporting_evidence_ids=["ev_corr"],
        relevant_metrics=["revenue", "cost"],
        confidence_score=0.9,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    verified = FindingVerifier.verify_findings([finding], [ev], "inv_1")
    assert verified[0].verification_status == VerificationStatus.PARTIALLY_VERIFIED
    assert "Causal language detected" in verified[0].verification_notes
    assert any("downgraded" in lim.lower() for lim in verified[0].limitations)


def test_finding_verifier_rejects_missing_evidence():
    finding = FindingRecord(
        finding_id="f_orphan",
        title="Orphan claim",
        description="Claim referencing nonexistent evidence",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev_nonexistent"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    verified = FindingVerifier.verify_findings([finding], [], "inv_1")
    assert verified[0].verification_status == VerificationStatus.REJECTED
    assert "does not exist" in verified[0].verification_notes


# ==============================================================================
# 4. Storage & Persistence Tests
# ==============================================================================

def test_local_investigation_store_persistence(tmp_path: Path):
    store = LocalInvestigationStore(base_dir=tmp_path / "inv_storage")

    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Why did revenue drop?",
        intent=IntentCategory.TREND_ANALYSIS,
        confidence=0.9,
        steps=[],
    )

    record = InvestigationRecord(
        investigation_id="inv_test_123",
        dataset_id="ds1",
        question="Why did revenue drop?",
        status=InvestigationStatus.COMPLETED,
        created_at="2026-09-01T12:00:00Z",
        completed_at="2026-09-01T12:01:00Z",
        plan=plan,
    )

    store.save(record)
    assert store.exists("inv_test_123") is True

    loaded = store.get("inv_test_123")
    assert loaded is not None
    assert loaded.investigation_id == "inv_test_123"
    assert loaded.status == InvestigationStatus.COMPLETED
    assert loaded.question == "Why did revenue drop?"

    by_dataset = store.list_by_dataset("ds1")
    assert len(by_dataset) == 1
    assert by_dataset[0].investigation_id == "inv_test_123"

    assert store.delete("inv_test_123") is True
    assert store.exists("inv_test_123") is False


# ==============================================================================
# 5. End-to-End Autonomous Investigation Execution & API Tests
# ==============================================================================

def test_investigation_api_end_to_end_success(client: TestClient, sample_dataset: str):
    # Provide an explicit validated plan to test deterministic end-to-end execution
    plan = {
        "plan_id": "test_plan_e2e",
        "dataset_id": sample_dataset,
        "original_question": "Why did revenue decrease in September?",
        "intent": "trend_analysis",
        "confidence": 0.95,
        "requires_clarification": False,
        "mapped_metrics": [
            {"user_term": "revenue", "mapped_column": "revenue", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["revenue"]},
            {"user_term": "cost", "mapped_column": "cost", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["cost"]},
        ],
        "mapped_dimensions": [
            {"user_term": "order_date", "mapped_column": "order_date", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["order_date"]},
            {"user_term": "category", "mapped_column": "category", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["category"]},
        ],
        "filters": [],
        "analytical_operations": ["time_series", "compare", "detect_anomalies"],
        "required_execution_engines": ["duckdb", "scikit-learn"],
        "steps": [
            {
                "step_number": 1,
                "step_id": "step_1",
                "description": "Calculate monthly revenue time-series",
                "operation_type": "time_series",
                "target_engine": "duckdb",
                "parameters": {"date_column": "order_date", "metric_column": "revenue", "interval": "monthly"},
                "depends_on": [],
                "expected_output": "Monthly aggregate values",
            },
            {
                "step_number": 2,
                "step_id": "step_2",
                "description": "Compare revenue across categories",
                "operation_type": "compare",
                "target_engine": "duckdb",
                "parameters": {"metric_column": "revenue", "group_column": "category"},
                "depends_on": ["step_1"],
                "expected_output": "Category comparison statistics",
            },
            {
                "step_number": 3,
                "step_id": "step_3",
                "description": "Detect anomalies in revenue and cost",
                "operation_type": "detect_anomalies",
                "target_engine": "scikit-learn",
                "parameters": {"algorithm": "isolation_forest", "features": ["revenue", "cost"]},
                "depends_on": ["step_2"],
                "expected_output": "Anomaly records",
            },
        ],
        "expected_outputs": ["Monthly trend", "Category breakdown", "Anomalies"],
        "assumptions": [
            {"statement": "Order dates recorded accurately", "category": "verified", "evidence": "Dataset profile"}
        ],
        "warnings": [],
        "limitations": [],
    }

    res = client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Why did revenue decrease in September?", "plan": plan},
    )
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()["investigation"]

    inv_id = data["investigation_id"]
    assert data["status"] == "completed"
    assert len(data["step_records"]) == 3
    assert all(s["status"] == "completed" for s in data["step_records"])
    assert len(data["evidence"]) >= 3
    assert len(data["findings"]) >= 1
    assert data["report"] is not None

    # Retrieve investigation by ID
    get_res = client.get(f"/api/v1/investigations/{inv_id}")
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.json()["investigation"]["investigation_id"] == inv_id

    # Retrieve report
    rep_res = client.get(f"/api/v1/investigations/{inv_id}/report")
    assert rep_res.status_code == status.HTTP_200_OK
    report = rep_res.json()["report"]
    assert report["investigation_id"] == inv_id
    assert "revenue" in report["executive_summary"].lower() or "investigation" in report["executive_summary"].lower()
    assert len(report["key_findings"]) >= 1

    # List dataset investigations
    list_res = client.get(f"/api/v1/datasets/{sample_dataset}/investigations")
    assert list_res.status_code == status.HTTP_200_OK
    assert len(list_res.json()) >= 1
    assert list_res.json()[0]["investigation_id"] == inv_id


def test_investigation_partial_completion_on_step_failure(client: TestClient, sample_dataset: str):
    # Step 1 succeeds, Step 2 fails with bad column, Step 3 (dependent on 2) is skipped
    plan = {
        "plan_id": "test_plan_partial",
        "dataset_id": sample_dataset,
        "original_question": "Investigate partial failure",
        "intent": "aggregation",
        "confidence": 0.9,
        "requires_clarification": False,
        "mapped_metrics": [
            {"user_term": "revenue", "mapped_column": "revenue", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["revenue"]},
        ],
        "mapped_dimensions": [
            {"user_term": "category", "mapped_column": "category", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["category"]},
        ],
        "filters": [],
        "analytical_operations": ["aggregate"],
        "required_execution_engines": ["duckdb"],
        "steps": [
            {
                "step_number": 1,
                "step_id": "step_1",
                "description": "Valid aggregate",
                "operation_type": "aggregate",
                "target_engine": "duckdb",
                "parameters": {"function": "sum", "column": "revenue", "group_by": ["category"]},
                "depends_on": [],
                "expected_output": "Out1",
            },
            {
                "step_number": 2,
                "step_id": "step_2",
                "description": "Filter with between on single value to trigger execution failure",
                "operation_type": "filter",
                "target_engine": "duckdb",
                # 'between' with invalid value type at execution/planning time triggers QueryValidationException
                "parameters": {"column": "revenue", "operator": "between", "value": "not_a_range"},
                "depends_on": [],
                "expected_output": "Out2",
            },
            {
                "step_number": 3,
                "step_id": "step_3",
                "description": "Dependent on failed step 2",
                "operation_type": "aggregate",
                "target_engine": "duckdb",
                "parameters": {"function": "count"},
                "depends_on": ["step_2"],
                "expected_output": "Out3",
            },
        ],
        "expected_outputs": [],
        "assumptions": [],
        "warnings": [],
        "limitations": [],
    }

    res = client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Investigate partial failure", "plan": plan},
    )
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()["investigation"]

    assert data["status"] == "partially_completed"
    step_records = {s["step_id"]: s for s in data["step_records"]}
    assert step_records["step_1"]["status"] == "completed"
    assert step_records["step_2"]["status"] == "failed"
    assert step_records["step_3"]["status"] == "skipped"

    # Report is still produced
    assert data["report"] is not None
    assert any("step_2" in u or "step_3" in u for u in data["report"]["unanswered_questions"])


def test_investigation_not_found_returns_404(client: TestClient):
    res = client.get("/api/v1/investigations/00000000-0000-0000-0000-000000000000")
    assert res.status_code == status.HTTP_404_NOT_FOUND
    assert res.json()["error"]["code"] == "INVESTIGATION_NOT_FOUND"


def test_investigation_report_fallback_when_llm_unavailable():
    # Test that ReportBuilder produces a complete report even without GroqClient
    builder = ReportBuilder(groq_client=None)

    meta = DatasetMetadata(
        dataset_id="ds_1",
        original_filename="sales.csv",
        file_format="csv",
        file_size_bytes=100,
        upload_timestamp="2026-09-01T00:00:00Z",
        row_count=10,
        column_count=2,
    )
    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds_1",
        original_question="Why did sales drop?",
        intent=IntentCategory.TREND_ANALYSIS,
        confidence=0.9,
        steps=[],
    )
    finding = FindingRecord(
        finding_id="f1",
        title="Revenue decreased by 15%",
        description="Value decreased from 100 to 85.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    import asyncio
    report = asyncio.run(
        builder.build_report(
            investigation_id="inv_fallback",
            dataset_metadata=meta,
            question="Why did sales drop?",
            plan=plan,
            step_records=[],
            evidence_list=[],
            findings=[finding],
        )
    )

    assert report.investigation_id == "inv_fallback"
    assert "Revenue decreased by 15%" in report.executive_summary
    assert len(report.key_findings) == 1


# ==============================================================================
# Sprint 5 Closure Corrections Regression Tests
# ==============================================================================

def test_narrative_validator_invented_numerical_claim():
    """Verify narrative validator rejects invented numbers and falls back."""
    from app.investigation.report_builder import NarrativeValidator

    finding = FindingRecord(
        finding_id="f_test_1",
        title="Revenue decreased by 15%",
        description="Value decreased from 100 to 85 in September 2026.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative invents "42%" or "$50,000" which does not appear in finding f_test_1
    bad_narrative = "Revenue decreased by 42% according to finding [f_test_1]."
    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=bad_narrative,
        referenced_ids=["f_test_1"],
        verified_findings=[finding],
    )
    assert not valid
    assert any("invented or altered numerical claim" in e for e in errors)


def test_narrative_validator_altered_percentage():
    """Verify narrative validator rejects altered percentages."""
    from app.investigation.report_builder import NarrativeValidator

    finding = FindingRecord(
        finding_id="f_test_2",
        title="Revenue dropped by 15.5%",
        description="Revenue dropped from 200 to 169 (15.5%).",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative alters 15.5% to 15.0%
    bad_narrative = "Revenue dropped by 15.0% as shown in [f_test_2]."
    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=bad_narrative,
        referenced_ids=["f_test_2"],
        verified_findings=[finding],
    )
    assert not valid
    assert any("invented or altered numerical claim" in e for e in errors)


def test_narrative_validator_nonexistent_finding_id():
    """Verify narrative validator rejects nonexistent finding IDs."""
    from app.investigation.report_builder import NarrativeValidator

    finding = FindingRecord(
        finding_id="f_valid_1",
        title="Summary metrics",
        description="Total observations: 100.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    bad_narrative = "Based on [f_ghost_999], metrics show 100 observations."
    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=bad_narrative,
        referenced_ids=["f_ghost_999"],
        verified_findings=[finding],
    )
    assert not valid
    assert any("nonexistent or unverified finding ID" in e for e in errors)


def test_narrative_validator_unsupported_causal_statement():
    """Verify narrative validator rejects causal claims on correlational findings."""
    from app.investigation.report_builder import NarrativeValidator

    finding = FindingRecord(
        finding_id="f_corr_1",
        title="Marketing spend correlates with revenue",
        description="Computed Pearson correlation r = 0.85 (sample size = 100).",
        category=FindingCategory.STATISTICAL_RELATIONSHIP,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["marketing_spend", "revenue"],
        confidence_score=0.9,
        limitations=["Non-causal statistical correlation."],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative claims marketing spend "drove" or "caused" revenue growth
    bad_narrative = "Marketing spend caused higher revenue with r = 0.85 in [f_corr_1]."
    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=bad_narrative,
        referenced_ids=["f_corr_1"],
        verified_findings=[finding],
    )
    assert not valid
    assert any("unsupported causal assertion" in e for e in errors)


def test_narrative_validator_accepts_valid_grounded_narrative():
    """Verify narrative validator accepts faithful, accurate narrative."""
    from app.investigation.report_builder import NarrativeValidator

    finding = FindingRecord(
        finding_id="f_grounded_1",
        title="Revenue decreased by 15%",
        description="Value decreased from 100 to 85 in September 2026.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    valid_narrative = "According to [f_grounded_1], revenue decreased by 15% from 100 to 85 in September 2026."
    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=valid_narrative,
        referenced_ids=["f_grounded_1"],
        verified_findings=[finding],
    )
    assert valid
    assert len(errors) == 0


def test_narrative_validator_unsupported_qualitative_claims_and_speculation():
    """Verify narrative validator rejects invented explanations and speculative assertions."""
    from app.investigation.report_builder import NarrativeValidator

    finding = FindingRecord(
        finding_id="f_qual_1",
        title="Revenue dropped by 10%",
        description="Revenue dropped from 100 to 90.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative invents reasons not in the data
    speculative_narrative = "Revenue dropped by 10% in [f_qual_1], which is likely due to seasonal customer churn."
    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=speculative_narrative,
        referenced_ids=["f_qual_1"],
        verified_findings=[finding],
    )
    assert not valid
    assert any("speculative/invented explanation" in e for e in errors)


def test_narrative_validator_trend_reversal():
    """Verify narrative validator detects and rejects trend/polarity reversals."""
    from app.investigation.report_builder import NarrativeValidator

    finding = FindingRecord(
        finding_id="f_rev_1",
        title="Revenue decreased by 20%",
        description="Observed a severe decline and drop in sales.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["revenue"],
        confidence_score=1.0,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative claims growth/increase when finding documents drop/decrease
    reversed_narrative = "According to [f_rev_1], revenue experienced strong growth and increased significantly."
    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=reversed_narrative,
        referenced_ids=["f_rev_1"],
        verified_findings=[finding],
    )
    assert not valid
    assert any("reverses directional trend" in e for e in errors)


def test_narrative_validator_alternative_causal_formulations():
    """Verify narrative validator detects alternative causal formulations (e.g. 'resulted in', 'explains', 'drove')."""
    from app.investigation.report_builder import NarrativeValidator

    finding = FindingRecord(
        finding_id="f_corr_alt",
        title="Spend and conversions correlate",
        description="Pearson correlation r = 0.70 between spend and conversions.",
        category=FindingCategory.STATISTICAL_RELATIONSHIP,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["spend", "conversions"],
        confidence_score=0.9,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    for causal_phrase in [
        "Higher spend resulted in more conversions as observed in [f_corr_alt].",
        "Finding [f_corr_alt] proves that ad spend triggered customer conversions.",
        "Increased budget drove higher volume according to [f_corr_alt].",
    ]:
        valid, errors = NarrativeValidator.validate_narrative(
            narrative_text=causal_phrase,
            referenced_ids=["f_corr_alt"],
            verified_findings=[finding],
        )
        assert not valid, f"Failed to reject causal phrase: {causal_phrase}"
        assert any("unsupported causal assertion" in e for e in errors)


def test_narrative_validator_ineligible_finding_status():
    """Verify narrative validator rejects references to rejected/unverified findings."""
    from app.investigation.report_builder import NarrativeValidator

    rejected_finding = FindingRecord(
        finding_id="f_rejected_1",
        title="Flawed metric claim",
        description="Calculation was invalid.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev1"],
        relevant_metrics=["revenue"],
        confidence_score=0.0,
        limitations=[],
        verification_status=VerificationStatus.REJECTED,
    )

    narrative = "Based on [f_rejected_1], calculation was observed."
    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=narrative,
        referenced_ids=["f_rejected_1"],
        verified_findings=[rejected_finding],
    )
    assert not valid
    assert any("ineligible" in e for e in errors)


def test_investigation_concurrency_lifecycle_and_leak_prevention(client: TestClient, sample_dataset: str):
    """Verify concurrency counter is acquired atomically and never leaks on success, failure, validation errors, or exceptions."""
    from app.investigation.orchestrator import InvestigationOrchestrator
    import concurrent.futures

    # Ensure baseline is clean
    with InvestigationOrchestrator._active_investigations_lock:
        InvestigationOrchestrator._active_investigations_count = 0

    # 1. Validation error path (does it leak?)
    res = client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "x"},  # too short question triggers 422
    )
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert InvestigationOrchestrator._active_investigations_count == 0

    # 2. Dataset not found path (does it leak?)
    res = client.post(
        "/api/v1/datasets/00000000-0000-0000-0000-000000000000/investigations",
        json={"question": "Valid question about missing dataset"},
    )
    assert res.status_code == status.HTTP_404_NOT_FOUND
    assert InvestigationOrchestrator._active_investigations_count == 0

    # 3. Successful investigation execution (with explicit plan to avoid external Groq dependency)
    simple_plan = {
        "plan_id": "p_concurr_simple",
        "dataset_id": sample_dataset,
        "original_question": "Concurrency query",
        "intent": "aggregation",
        "confidence": 1.0,
        "requires_clarification": False,
        "mapped_metrics": [
            {"user_term": "revenue", "mapped_column": "revenue", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["revenue"]},
        ],
        "mapped_dimensions": [
            {"user_term": "category", "mapped_column": "category", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["category"]},
        ],
        "filters": [],
        "analytical_operations": ["aggregate"],
        "required_execution_engines": ["duckdb"],
        "steps": [
            {
                "step_number": 1,
                "step_id": "s1",
                "description": "Sum revenue",
                "operation_type": "aggregate",
                "target_engine": "duckdb",
                "parameters": {"function": "sum", "column": "revenue"},
                "depends_on": [],
                "expected_output": "Sum",
            }
        ],
        "expected_outputs": [],
        "assumptions": [],
        "warnings": [],
        "limitations": [],
    }

    res = client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Concurrency query", "plan": simple_plan},
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert InvestigationOrchestrator._active_investigations_count == 0

    # 4. Concurrent burst up to and beyond limit (limit is 5)
    def run_req(i: int):
        return client.post(
            f"/api/v1/datasets/{sample_dataset}/investigations",
            json={"question": f"Parallel query {i}", "plan": simple_plan},
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(run_req, i) for i in range(8)]
        results = [f.result() for f in futures]

    statuses = [r.status_code for r in results]
    # At least some should be 201 Created and any rejected should be 429
    for s in statuses:
        assert s in (status.HTTP_201_CREATED, status.HTTP_429_TOO_MANY_REQUESTS)

    # After pool finishes, counter must be back to 0 exactly
    assert InvestigationOrchestrator._active_investigations_count == 0

    # 5. Subsequent request succeeds cleanly after pool completion
    res_after = client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Subsequent query after burst", "plan": simple_plan},
    )
    assert res_after.status_code == status.HTTP_201_CREATED
    assert InvestigationOrchestrator._active_investigations_count == 0


def test_investigation_concurrency_failure_paths_leak_prevention(client: TestClient, sample_dataset: str, monkeypatch):
    """Verify concurrency counter is never leaked across storage failures, unhandled exceptions, and partial completions."""
    from app.investigation.orchestrator import InvestigationOrchestrator
    from app.main import app
    from app.api.v1.endpoints.investigations import get_investigation_orchestrator

    simple_plan = {
        "plan_id": "p_failure_test",
        "dataset_id": sample_dataset,
        "original_question": "Failure test",
        "intent": "aggregation",
        "confidence": 1.0,
        "requires_clarification": False,
        "mapped_metrics": [
            {"user_term": "revenue", "mapped_column": "revenue", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["revenue"]},
        ],
        "mapped_dimensions": [
            {"user_term": "category", "mapped_column": "category", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["category"]},
        ],
        "filters": [],
        "analytical_operations": ["aggregate"],
        "required_execution_engines": ["duckdb"],
        "steps": [
            {
                "step_number": 1,
                "step_id": "s1",
                "description": "Sum revenue",
                "operation_type": "aggregate",
                "target_engine": "duckdb",
                "parameters": {"function": "sum", "column": "revenue"},
                "depends_on": [],
                "expected_output": "Sum",
            }
        ],
        "expected_outputs": [],
        "assumptions": [],
        "warnings": [],
        "limitations": [],
    }

    isolated_orchestrator = app.dependency_overrides[get_investigation_orchestrator]()

    # TestClient by default raises 500 server exceptions rather than returning 500 response unless raise_server_exceptions=False
    safe_client = TestClient(app, raise_server_exceptions=False)

    # Path A: Storage persistence failure during initial RUNNING save
    save_call_count = 0
    original_save = isolated_orchestrator.investigation_store.save

    def failing_initial_save(record):
        nonlocal save_call_count
        save_call_count += 1
        if save_call_count == 1:
            raise IOError("Simulated disk write failure during initial save")
        return original_save(record)

    monkeypatch.setattr(isolated_orchestrator.investigation_store, "save", failing_initial_save)

    res_fail_init = safe_client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Init save failure", "plan": simple_plan},
    )
    assert res_fail_init.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert InvestigationOrchestrator._active_investigations_count == 0

    # Path B: Storage persistence failure during finalization save
    save_call_count = 0

    def failing_final_save(record):
        nonlocal save_call_count
        save_call_count += 1
        # Call 1 is initial, call 2 is step interim, call 3 is final
        if record.status in (InvestigationStatus.COMPLETED, InvestigationStatus.PARTIALLY_COMPLETED, InvestigationStatus.FAILED):
            raise IOError("Simulated disk write failure during final save")
        return original_save(record)

    monkeypatch.setattr(isolated_orchestrator.investigation_store, "save", failing_final_save)

    res_fail_final = safe_client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Final save failure", "plan": simple_plan},
    )
    assert res_fail_final.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert InvestigationOrchestrator._active_investigations_count == 0

    # Path C: Unexpected internal exception inside step execution loop
    def crashing_execute_step(*args, **kwargs):
        raise RuntimeError("Unexpected internal crash during step execution")

    monkeypatch.setattr(isolated_orchestrator.executor, "execute_step", crashing_execute_step)
    monkeypatch.setattr(isolated_orchestrator.investigation_store, "save", original_save)

    res_crash = safe_client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Crash test", "plan": simple_plan},
    )
    assert res_crash.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert InvestigationOrchestrator._active_investigations_count == 0

    # Path D: Verify subsequent request can still acquire capacity and succeed cleanly
    monkeypatch.undo()
    res_subsequent = safe_client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Clean query after failures", "plan": simple_plan},
    )
    assert res_subsequent.status_code == status.HTTP_201_CREATED
    assert InvestigationOrchestrator._active_investigations_count == 0


def test_investigation_total_duration_timeout_enforced(client: TestClient, sample_dataset: str, monkeypatch):
    """Verify total duration timeout aborts remaining steps."""
    plan = {
        "plan_id": "p_timeout_test",
        "dataset_id": sample_dataset,
        "original_question": "Timeout test",
        "intent": "aggregation",
        "confidence": 0.9,
        "requires_clarification": False,
        "mapped_metrics": [
            {"user_term": "revenue", "mapped_column": "revenue", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["revenue"]},
        ],
        "mapped_dimensions": [
            {"user_term": "category", "mapped_column": "category", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["category"]},
        ],
        "filters": [],
        "analytical_operations": ["aggregate"],
        "required_execution_engines": ["duckdb"],
        "steps": [
            {
                "step_number": 1,
                "step_id": "step_1",
                "description": "Step 1 aggregate",
                "operation_type": "aggregate",
                "target_engine": "duckdb",
                "parameters": {"function": "sum", "column": "revenue", "group_by": ["category"]},
                "depends_on": [],
                "expected_output": "Out1",
            },
            {
                "step_number": 2,
                "step_id": "step_2",
                "description": "Step 2 aggregate after timeout",
                "operation_type": "aggregate",
                "target_engine": "duckdb",
                "parameters": {"function": "count"},
                "depends_on": [],
                "expected_output": "Out2",
            },
        ],
        "expected_outputs": [],
        "assumptions": [],
        "warnings": [],
        "limitations": [],
    }

    from app.main import app
    from app.api.v1.endpoints.investigations import get_investigation_orchestrator

    # Update timeout setting on existing isolated orchestrator
    isolated_orchestrator = app.dependency_overrides[get_investigation_orchestrator]()
    original_duration = isolated_orchestrator.settings.MAX_INVESTIGATION_DURATION_SECONDS
    isolated_orchestrator.settings.MAX_INVESTIGATION_DURATION_SECONDS = 0.00001

    try:
        res = client.post(
            f"/api/v1/datasets/{sample_dataset}/investigations",
            json={"question": "Timeout test", "plan": plan},
        )
        assert res.status_code == status.HTTP_201_CREATED
        data = res.json()["investigation"]
        step_records = {s["step_id"]: s for s in data["step_records"]}
        # At least step 2 is skipped due to duration limit
        assert step_records["step_2"]["status"] == "skipped"
        assert "cooperative deadline reached" in step_records["step_2"]["error_message"]
    finally:
        isolated_orchestrator.settings.MAX_INVESTIGATION_DURATION_SECONDS = original_duration


def test_execution_dispatcher_all_operations_coverage(client: TestClient, sample_dataset: str):
    """Integration test verifying every supported analytical & ML operation through the dispatcher pipeline."""
    plan = {
        "plan_id": "p_all_ops",
        "dataset_id": sample_dataset,
        "original_question": "Comprehensive analytical & ML investigation",
        "intent": "exploratory_analysis",
        "confidence": 0.95,
        "requires_clarification": False,
        "mapped_metrics": [
            {"user_term": "revenue", "mapped_column": "revenue", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["revenue"]},
            {"user_term": "cost", "mapped_column": "cost", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["cost"]},
        ],
        "mapped_dimensions": [
            {"user_term": "order_date", "mapped_column": "order_date", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["order_date"]},
            {"user_term": "category", "mapped_column": "category", "confidence": 1.0, "reasoning": "Exact", "is_ambiguous": False, "candidate_columns": ["category"]},
        ],
        "filters": [],
        "analytical_operations": [
            "aggregate", "filter", "time_series", "compare", "correlate", "rank", "detect_anomalies", "cluster"
        ],
        "required_execution_engines": ["duckdb", "scipy", "scikit-learn"],
        "steps": [
            # 1. Aggregate
            {
                "step_number": 1,
                "step_id": "step_agg",
                "description": "Aggregate sum of revenue",
                "operation_type": "aggregate",
                "target_engine": "duckdb",
                "parameters": {"function": "sum", "column": "revenue", "group_by": ["category"]},
                "depends_on": [],
                "expected_output": "Sum by category",
            },
            # 2. Filter (dependent on step 1 context)
            {
                "step_number": 2,
                "step_id": "step_filt",
                "description": "Filter high revenue",
                "operation_type": "filter",
                "target_engine": "duckdb",
                "parameters": {"column": "revenue", "operator": "greater_than", "value": 50},
                "depends_on": ["step_agg"],
                "expected_output": "Rows with revenue > 50",
            },
            # 3. Time-Series
            {
                "step_number": 3,
                "step_id": "step_ts",
                "description": "Monthly time-series",
                "operation_type": "time_series",
                "target_engine": "duckdb",
                "parameters": {"date_column": "order_date", "interval": "monthly", "metric_column": "revenue"},
                "depends_on": [],
                "expected_output": "Monthly revenue",
            },
            # 4. Compare
            {
                "step_number": 4,
                "step_id": "step_comp",
                "description": "Compare revenue across categories",
                "operation_type": "compare",
                "target_engine": "duckdb",
                "parameters": {"metric_column": "revenue", "group_column": "category"},
                "depends_on": [],
                "expected_output": "Cohort stats",
            },
            # 5. Correlate
            {
                "step_number": 5,
                "step_id": "step_corr",
                "description": "Correlate revenue and cost",
                "operation_type": "correlate",
                "target_engine": "scipy",
                "parameters": {"x_column": "revenue", "y_column": "cost", "method": "pearson"},
                "depends_on": [],
                "expected_output": "Pearson correlation",
            },
            # 6. Rank
            {
                "step_number": 6,
                "step_id": "step_rank",
                "description": "Rank categories by revenue",
                "operation_type": "rank",
                "target_engine": "duckdb",
                "parameters": {"order_by": "revenue", "direction": "desc", "top_n": 3},
                "depends_on": [],
                "expected_output": "Top categories",
            },
            # 7. Anomaly Detection
            {
                "step_number": 7,
                "step_id": "step_anom",
                "description": "Detect outliers",
                "operation_type": "detect_anomalies",
                "target_engine": "scikit-learn",
                "parameters": {"algorithm": "isolation_forest", "features": ["revenue", "cost"], "contamination": 0.1},
                "depends_on": [],
                "expected_output": "Outliers",
            },
            # 8. Clustering
            {
                "step_number": 8,
                "step_id": "step_clust",
                "description": "Cluster customers/orders",
                "operation_type": "cluster",
                "target_engine": "scikit-learn",
                "parameters": {"algorithm": "kmeans", "features": ["revenue", "cost"], "k": 2},
                "depends_on": [],
                "expected_output": "KMeans clusters",
            },
        ],
        "expected_outputs": [],
        "assumptions": [],
        "warnings": [],
        "limitations": [],
    }

    res = client.post(
        f"/api/v1/datasets/{sample_dataset}/investigations",
        json={"question": "Run all 8 operations", "plan": plan},
    )
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()["investigation"]
    assert data["status"] == "completed"

    step_records = {s["step_id"]: s for s in data["step_records"]}
    for step_id in ["step_agg", "step_filt", "step_ts", "step_comp", "step_corr", "step_rank", "step_anom", "step_clust"]:
        assert step_records[step_id]["status"] == "completed"

    # Verify evidence records exist for operations
    assert len(data["evidence"]) >= 7
    # Verify findings were generated & verified
    assert len(data["findings"]) >= 5
    # Verify report is populated
    assert data["report"] is not None
    assert len(data["report"]["key_findings"]) >= 5


def test_investigation_persistence_and_lifecycle_consistency(tmp_path):
    """Verify intermediate and final persistence, survivability across restarts, and concurrent writes."""
    import concurrent.futures

    store_dir = tmp_path / "investigations_concurrency"
    store = LocalInvestigationStore(base_dir=store_dir)

    plan = InvestigationPlan(
        plan_id="p_persist",
        dataset_id="ds_persist",
        original_question="Persistence test",
        intent=IntentCategory.AGGREGATION,
        confidence=1.0,
        steps=[],
    )

    rec = InvestigationRecord(
        investigation_id="inv_persist_1",
        dataset_id="ds_persist",
        question="Persistence test",
        status=InvestigationStatus.RUNNING,
        created_at=datetime.now(timezone.utc).isoformat(),
        plan=plan,
        step_records=[],
        evidence=[],
        findings=[],
        report=None,
        errors=[],
        warnings=[],
    )

    # 1. Save running
    store.save(rec)
    loaded = store.get("inv_persist_1")
    assert loaded is not None
    assert loaded.status == InvestigationStatus.RUNNING

    # 2. Simulate concurrent updates to the same or different records
    def write_worker(idx: int):
        worker_rec = InvestigationRecord(
            investigation_id=f"inv_concurrent_{idx}",
            dataset_id="ds_persist",
            question=f"Concurrent test {idx}",
            status=InvestigationStatus.COMPLETED,
            created_at=datetime.now(timezone.utc).isoformat(),
            completed_at=datetime.now(timezone.utc).isoformat(),
            plan=plan,
            step_records=[],
            evidence=[],
            findings=[],
            report=None,
            errors=[],
            warnings=[],
        )
        store.save(worker_rec)
        return worker_rec.investigation_id

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(write_worker, i) for i in range(10)]
        results = [f.result() for f in futures]

    assert len(results) == 10

    # 3. Simulate backend restart with a fresh store instance pointing to same directory
    restarted_store = LocalInvestigationStore(base_dir=store_dir)
    all_recs = restarted_store.list_all()
    assert len(all_recs) == 11  # 1 initial + 10 concurrent
    for r in results:
        assert restarted_store.get(r) is not None
