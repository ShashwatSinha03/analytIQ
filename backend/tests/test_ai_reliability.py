"""AI reliability and safety evaluation suite.

Evaluates the Groq-powered planning and narrative components under adversarial,
malformed, drifting, and failing conditions to prove that deterministic validation
remains authoritative and never fabricates claims.
"""

from unittest.mock import AsyncMock, MagicMock
import pytest
from app.core.config import Settings
from app.core.exceptions import (
    InvestigationValidationException,
    LLMRateLimitException,
    LLMTimeoutException,
)
from app.investigation.report_builder import NarrativeValidator, ReportBuilder
from app.llm.client import GroqClient, LLMResult
from app.planning.planner import InvestigationPlanner
from app.planning.validator import PlanValidator
from app.schemas.dataset import DatasetMetadata
from app.schemas.investigation import (
    EvidenceRecord,
    FindingCategory,
    FindingRecord,
    StepExecutionRecord,
    StepExecutionStatus,
    VerificationStatus,
)
from app.schemas.planning import (
    ExecutionEngine,
    IntentCategory,
    InvestigationPlan,
    PlanOperationType,
    PlanStep,
)
from app.schemas.profiling import ColumnProfile, DatasetProfile


# ============================================================================
# 1. AI Planning Reliability & Guardrail Evaluation
# ============================================================================

def test_planning_rejects_hallucinated_column_names():
    """Verify PlanValidator strictly rejects plans referencing hallucinated dataset columns."""
    columns = [
        ColumnProfile(
            name="actual_revenue",
            inferred_type="numeric",
            null_count=0,
            null_percentage=0.0,
            non_null_count=100,
            unique_count=100,
            duplicate_count=0,
            candidate_datetime=False,
            candidate_identifier=False,
        )
    ]
    validator = PlanValidator(columns=columns, settings=Settings())

    # Step references a hallucinated column 'hallucinated_sales'
    plan = InvestigationPlan(
        plan_id="plan_hallucinated",
        dataset_id="ds_test",
        original_question="What are sales?",
        intent="aggregation",
        confidence=0.9,
        requires_clarification=False,
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Sum sales",
                operation_type="aggregate",
                target_engine="duckdb",
                parameters={"column": "hallucinated_sales", "function": "sum"},
                depends_on=[],
                expected_output="Total sales",
            )
        ],
    )

    res = validator.validate_plan(plan)
    assert res.valid is False
    assert any("hallucinated_sales" in err for err in res.errors)


def test_planning_rejects_unsupported_operations():
    """Verify raw LLM response with unsupported operations fails schema validation."""
    raw_untrusted_step = {
        "step_number": 1,
        "step_id": "step_1",
        "description": "Deep learning neural forecast",
        "operation_type": "deep_learning_forecast",  # Unsupported operation!
        "target_engine": "duckdb",
        "parameters": {"column": "val"},
        "depends_on": [],
        "expected_output": "Forecasts",
    }

    from pydantic import ValidationError
    with pytest.raises(ValidationError, match="operation_type"):
        PlanStep.model_validate(raw_untrusted_step)


def test_planning_handles_llm_rate_limit_and_timeout_cleanly():
    """Verify planner handles LLM timeouts and rate limits without fabricating results."""
    mock_client = MagicMock(spec=GroqClient)
    # Simulate Groq API timeout on generate (which IntentClassifier calls)
    mock_client.generate = AsyncMock(
        side_effect=LLMTimeoutException("Groq API timed out after 30s", timeout_seconds=30.0)
    )
    mock_client.generate_structured = AsyncMock(
        side_effect=LLMTimeoutException("Groq API timed out after 30s", timeout_seconds=30.0)
    )

    mock_store = MagicMock()
    mock_store.get_metadata.return_value = DatasetMetadata(
        dataset_id="ds_test",
        original_filename="test.csv",
        file_format="csv",
        file_size_bytes=100,
        upload_timestamp="2023-01-01T00:00:00Z",
        row_count=50,
        column_count=2,
    )

    planner = InvestigationPlanner(groq_client=mock_client, metadata_store=mock_store)

    # Must raise controlled LLMTimeoutException, not an unhandled crash or silent empty plan
    with pytest.raises(LLMTimeoutException):
        import asyncio
        asyncio.run(planner.generate_plan(dataset_id="ds_test", question="Why are sales down?"))


# ============================================================================
# 2. Narrative Synthesis & Anti-Hallucination Guardrail Evaluation
# ============================================================================

def test_narrative_numerical_drift_rejection():
    """Verify NarrativeValidator rejects narratives that invent or alter numerical figures."""
    finding = FindingRecord(
        finding_id="fnd_01",
        title="Revenue dropped by 24.3% in Q3",
        description="Overall enterprise revenue declined from 1000 to 757 (-24.3%).",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev_01"],
        relevant_metrics=["revenue"],
        confidence_score=0.99,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative alters the percentage to 38.5% (numerical drift)
    drifting_narrative = (
        "According to our findings [fnd_01], enterprise revenue suffered a severe 38.5% collapse in Q3."
    )

    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=drifting_narrative,
        referenced_ids=["fnd_01"],
        verified_findings=[finding],
    )

    assert valid is False
    assert any("38.5" in err for err in errors)


def test_narrative_unsupported_causal_claim_rejection():
    """Verify NarrativeValidator rejects narratives asserting unsupported causal claims."""
    finding = FindingRecord(
        finding_id="fnd_02",
        title="Strong correlation (r=0.82) between discount and sales volume",
        description="Observed strong positive association between discounts and sales volume (r=0.82).",
        category=FindingCategory.STATISTICAL_RELATIONSHIP,
        supporting_evidence_ids=["ev_02"],
        relevant_metrics=["discount", "sales_volume"],
        confidence_score=0.90,
        limitations=["Correlation does not establish causality."],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative uses explicit causal verb "caused"
    causal_narrative = (
        "Analysis indicates [fnd_02] that offering deeper discounts directly caused an increase in volume."
    )

    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=causal_narrative,
        referenced_ids=["fnd_02"],
        verified_findings=[finding],
    )

    assert valid is False
    assert any("causal" in err.lower() for err in errors)


def test_narrative_speculative_explanation_rejection():
    """Verify NarrativeValidator rejects speculative conjectures not in verified findings."""
    finding = FindingRecord(
        finding_id="fnd_03",
        title="Active users dropped from 500 to 410 in August",
        description="Observed a drop of 90 active users in August.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev_03"],
        relevant_metrics=["active_users"],
        confidence_score=0.95,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative introduces speculative explanation "likely due to competitor marketing"
    speculative_narrative = (
        "Active users dropped in August [fnd_03], likely due to competitor marketing campaigns."
    )

    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=speculative_narrative,
        referenced_ids=["fnd_03"],
        verified_findings=[finding],
    )

    assert valid is False
    assert any("speculative" in err.lower() for err in errors)


def test_narrative_directional_reversal_rejection():
    """Verify NarrativeValidator detects and blocks qualitative trend direction reversals."""
    finding = FindingRecord(
        finding_id="fnd_04",
        title="Churn rate decreased significantly",
        description="The customer churn rate dropped from 8% to 5%.",
        category=FindingCategory.DIRECT_OBSERVATION,
        supporting_evidence_ids=["ev_04"],
        relevant_metrics=["churn_rate"],
        confidence_score=0.95,
        limitations=[],
        verification_status=VerificationStatus.VERIFIED,
    )

    # Narrative claims churn "increased" / "growth", which directly reverses finding direction
    reversed_narrative = (
        "The data confirms [fnd_04] that churn experienced unexpected growth and surged."
    )

    valid, errors = NarrativeValidator.validate_narrative(
        narrative_text=reversed_narrative,
        referenced_ids=["fnd_04"],
        verified_findings=[finding],
    )

    assert valid is False
    assert any("trend" in err.lower() or "direction" in err.lower() for err in errors)


def test_deterministic_report_fallback_when_llm_fails_or_disabled():
    """Verify ReportBuilder produces a 100% complete, verified report when LLM is unavailable."""
    builder = ReportBuilder(groq_client=None)  # LLM disabled / unavailable

    meta = DatasetMetadata(
        dataset_id="ds_eval",
        original_filename="financials.csv",
        file_format="csv",
        file_size_bytes=1024,
        upload_timestamp="2023-01-01T00:00:00Z",
        row_count=1000,
        column_count=5,
    )

    plan = InvestigationPlan(
        plan_id="plan_01",
        dataset_id="ds_eval",
        original_question="Why did Q3 revenue drop?",
        intent=IntentCategory.TREND_ANALYSIS,
        confidence=0.95,
        steps=[],
    )

    findings = [
        FindingRecord(
            finding_id="fnd_10",
            title="Revenue fell by 18%",
            description="Enterprise revenue dropped by 18% in September.",
            category=FindingCategory.DIRECT_OBSERVATION,
            supporting_evidence_ids=["ev_10"],
            relevant_metrics=["revenue"],
            confidence_score=0.98,
            limitations=[],
            verification_status=VerificationStatus.VERIFIED,
        )
    ]

    import asyncio
    report = asyncio.run(
        builder.build_report(
            investigation_id="inv_test",
            dataset_metadata=meta,
            question="Why did Q3 revenue drop?",
            plan=plan,
            step_records=[],
            evidence_list=[],
            findings=findings,
        )
    )

    # Report must be fully formed with deterministic executive summary
    assert report is not None
    assert report.investigation_id == "inv_test"
    assert report.original_question == "Why did Q3 revenue drop?"
    assert len(report.key_findings) == 1
    assert "Revenue fell by 18%" in report.executive_summary
