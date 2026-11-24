"""Comprehensive tests for Sprint 4: AI Question Understanding and Planning."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import (
    DatasetNotFoundException,
    LLMConfigurationException,
    LLMParseException,
    LLMRateLimitException,
    LLMServiceUnavailableException,
    LLMTimeoutException,
)
from app.llm.client import GroqClient, LLMResult
from app.planning.context_builder import DatasetContextBuilder
from app.planning.intent import IntentAnalysisResult, IntentClassifier
from app.planning.planner import InvestigationPlanner
from app.planning.semantic_mapper import SemanticMapper
from app.planning.validator import PlanValidator
from app.schemas.dataset import DatasetMetadata
from app.schemas.planning import (
    AssumptionCategory,
    ExecutionEngine,
    ExpectedOutputType,
    IntentCategory,
    InvestigationPlan,
    LLMMetadata,
    PlanAssumption,
    PlanClarification,
    PlanOperationType,
    PlanStep,
    PlanningRequest,
    SemanticColumnMapping,
)
from app.schemas.profiling import (
    CategoricalSummary,
    CategoricalValueFrequency,
    ColumnProfile,
    DatasetProfile,
    NumericSummary,
)


class MockGroqClient(GroqClient):
    """Controllable mock for GroqClient testing without live network calls."""

    def __init__(self, responses: Optional[List[Any]] = None, settings: Optional[Settings] = None):
        super().__init__(settings or Settings(GROQ_API_KEY="mock-groq-key"))
        self.responses = responses or []
        self.call_history: List[Dict[str, Any]] = []

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        response_format: Optional[Dict[str, str]] = None,
    ) -> LLMResult:
        self.call_history.append({
            "messages": messages,
            "temperature": temperature,
            "response_format": response_format,
        })

        if not self.responses:
            raise RuntimeError("MockGroqClient ran out of queued responses.")

        next_resp = self.responses.pop(0)
        if isinstance(next_resp, Exception):
            raise next_resp

        if isinstance(next_resp, str):
            clean = self._clean_json_markdown(next_resp)
            parsed = None
            if response_format:
                try:
                    parsed = json.loads(clean)
                except json.JSONDecodeError as exc:
                    raise LLMParseException(f"Model returned invalid JSON: {str(exc)}") from exc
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

        raise TypeError(f"Unsupported mock response type: {type(next_resp)}")


@pytest.fixture
def sample_columns() -> List[ColumnProfile]:
    """Sample diverse columns representing an e-commerce / sales dataset."""
    return [
        ColumnProfile(
            name="order_id",
            inferred_type="numeric",
            null_count=0,
            null_percentage=0.0,
            non_null_count=100,
            unique_count=100,
            duplicate_count=0,
            candidate_identifier=True,
            candidate_datetime=False,
            numeric_summary=NumericSummary(mean=50.5, median=50.0, min=1.0, max=100.0, std=29.0),
        ),
        ColumnProfile(
            name="order_date",
            inferred_type="datetime",
            null_count=0,
            null_percentage=0.0,
            non_null_count=100,
            unique_count=90,
            duplicate_count=10,
            candidate_identifier=False,
            candidate_datetime=True,
        ),
        ColumnProfile(
            name="revenue",
            inferred_type="numeric",
            null_count=2,
            null_percentage=2.0,
            non_null_count=98,
            unique_count=95,
            duplicate_count=3,
            candidate_identifier=False,
            candidate_datetime=False,
            numeric_summary=NumericSummary(mean=250.0, median=220.0, min=15.0, max=1200.0, std=150.0),
        ),
        ColumnProfile(
            name="cost",
            inferred_type="numeric",
            null_count=0,
            null_percentage=0.0,
            non_null_count=100,
            unique_count=90,
            duplicate_count=10,
            candidate_identifier=False,
            candidate_datetime=False,
            numeric_summary=NumericSummary(mean=120.0, median=100.0, min=10.0, max=600.0, std=70.0),
        ),
        ColumnProfile(
            name="category",
            inferred_type="categorical",
            null_count=0,
            null_percentage=0.0,
            non_null_count=100,
            unique_count=4,
            duplicate_count=96,
            candidate_identifier=False,
            candidate_datetime=False,
            categorical_summary=CategoricalSummary(
                top_values=[
                    CategoricalValueFrequency(value="Electronics", count=40, percentage=40.0),
                    CategoricalValueFrequency(value="Apparel", count=30, percentage=30.0),
                    CategoricalValueFrequency(value="Home", count=20, percentage=20.0),
                ]
            ),
        ),
        ColumnProfile(
            name="region",
            inferred_type="categorical",
            null_count=0,
            null_percentage=0.0,
            non_null_count=100,
            unique_count=3,
            duplicate_count=97,
            candidate_identifier=False,
            candidate_datetime=False,
            categorical_summary=CategoricalSummary(
                top_values=[
                    CategoricalValueFrequency(value="North", count=50, percentage=50.0),
                    CategoricalValueFrequency(value="South", count=30, percentage=30.0),
                    CategoricalValueFrequency(value="West", count=20, percentage=20.0),
                ]
            ),
        ),
    ]


@pytest.fixture
def sample_metadata() -> DatasetMetadata:
    return DatasetMetadata(
        dataset_id="test-dataset-123",
        original_filename="orders_q3.csv",
        file_format="csv",
        file_size_bytes=10240,
        upload_timestamp="2026-09-01T12:00:00Z",
        row_count=100,
        column_count=6,
    )


@pytest.fixture
def sample_profile(sample_columns: List[ColumnProfile]) -> DatasetProfile:
    return DatasetProfile(
        dataset_id="test-dataset-123",
        duplicate_rows_count=0,
        duplicate_rows_percentage=0.0,
        columns=sample_columns,
        warnings=[],
    )


# ==============================================================================
# 1. Context Builder Tests
# ==============================================================================

def test_context_builder_structures_columns_correctly(
    sample_metadata: DatasetMetadata,
    sample_profile: DatasetProfile,
):
    builder = DatasetContextBuilder()
    ctx = builder.build_context_dict(sample_metadata, sample_profile)

    assert ctx["dataset_id"] == "test-dataset-123"
    assert ctx["filename"] == "orders_q3.csv"
    assert ctx["row_count"] == 100
    assert ctx["column_count"] == 6

    assert "revenue" in ctx["candidate_metrics"]
    assert "cost" in ctx["candidate_metrics"]
    assert "order_id" not in ctx["candidate_metrics"]  # identifier candidate excluded from candidate metrics
    assert "order_date" in ctx["candidate_dates"]
    assert "category" in ctx["candidate_dimensions"]
    assert "region" in ctx["candidate_dimensions"]
    assert "order_id" in ctx["candidate_identifiers"]

    prompt_text = builder.build_context_prompt(sample_metadata, sample_profile)
    assert "Dataset Name: orders_q3.csv" in prompt_text
    assert "revenue (numeric" in prompt_text
    assert "order_date (datetime" in prompt_text


def test_context_builder_column_truncation():
    settings = Settings(LLM_CONTEXT_MAX_COLUMNS=2)
    builder = DatasetContextBuilder(settings=settings)

    cols = [
        ColumnProfile(name=f"c{i}", inferred_type="numeric", null_count=0, null_percentage=0.0, non_null_count=10, unique_count=10, duplicate_count=0)
        for i in range(10)
    ]
    meta = DatasetMetadata(
        dataset_id="trunc-ds",
        original_filename="trunc.csv",
        file_format="csv",
        file_size_bytes=100,
        upload_timestamp="2026-01-01T00:00:00Z",
        row_count=10,
        column_count=10,
    )
    prof = DatasetProfile(dataset_id="trunc-ds", duplicate_rows_count=0, duplicate_rows_percentage=0.0, columns=cols, warnings=[])

    ctx = builder.build_context_dict(meta, prof)
    assert len(ctx["columns"]) == 2
    assert ctx["columns_truncated"] is True

    prompt_str = builder.build_context_prompt(meta, prof)
    assert "... (truncated, total 10 columns)" in prompt_str


# ==============================================================================
# 2. Semantic Mapping Tests
# ==============================================================================

def test_semantic_mapper_exact_and_normalized(sample_columns: List[ColumnProfile]):
    mapper = SemanticMapper(sample_columns)

    # Exact match
    res1 = mapper.map_term("revenue")
    assert res1.mapped_column == "revenue"
    assert res1.confidence == 1.0
    assert res1.is_ambiguous is False

    # Normalized space to underscore match
    res2 = mapper.map_term("Order Date")
    assert res2.mapped_column == "order_date"
    assert res2.confidence == 1.0
    assert res2.is_ambiguous is False


def test_semantic_mapper_synonyms(sample_columns: List[ColumnProfile]):
    mapper = SemanticMapper(sample_columns)

    # "sales" maps to "revenue" via domain synonym
    res = mapper.map_term("sales")
    assert res.mapped_column == "revenue"
    assert res.confidence >= 0.85
    assert res.is_ambiguous is False


def test_semantic_mapper_ambiguous_matches():
    cols = [
        ColumnProfile(name="customer_id", inferred_type="numeric", null_count=0, null_percentage=0.0, non_null_count=10, unique_count=10, duplicate_count=0),
        ColumnProfile(name="customer_signup_date", inferred_type="datetime", null_count=0, null_percentage=0.0, non_null_count=10, unique_count=10, duplicate_count=0),
    ]
    mapper = SemanticMapper(cols)

    # "customer" matches both customer_id and customer_signup_date
    res = mapper.map_term("customer")
    assert res.is_ambiguous is True
    assert res.mapped_column is None
    assert set(res.candidate_columns) == {"customer_id", "customer_signup_date"}


def test_semantic_mapper_never_invents_columns(sample_columns: List[ColumnProfile]):
    mapper = SemanticMapper(sample_columns)

    # Term not matching anything
    res = mapper.map_term("nonexistent_profit_margin")
    assert res.mapped_column is None
    assert res.confidence == 0.0
    assert res.candidate_columns == []

    # LLM proposed mapping for hallucinated column
    llm_res = mapper.resolve_llm_mapping(
        user_term="profit",
        proposed_column="invented_profit_metric",
        reasoning="Assumed profit exists",
        confidence=0.9,
    )
    assert llm_res.mapped_column is None
    assert "does not exist in dataset schema" in llm_res.reasoning


# ==============================================================================
# 3. Intent Classification Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_intent_classification_aggregation():
    mock_resp = {
        "primary_intent": "aggregation",
        "confidence": 0.95,
        "metrics": ["revenue"],
        "dimensions": ["category"],
        "time_references": [],
        "filters": [],
        "expected_output_type": "table",
        "relevant_capabilities": ["duckdb_analytics"],
        "is_ambiguous": False,
    }
    client = MockGroqClient([mock_resp])
    classifier = IntentClassifier(client)
    res = await classifier.classify_intent("Show total revenue by category", "context")

    assert res.primary_intent == IntentCategory.AGGREGATION
    assert res.metrics == ["revenue"]
    assert res.dimensions == ["category"]
    assert res.clarification.required is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "intent_str, expected_enum",
    [
        ("comparison", IntentCategory.COMPARISON),
        ("trend_analysis", IntentCategory.TREND_ANALYSIS),
        ("correlation_analysis", IntentCategory.CORRELATION_ANALYSIS),
        ("anomaly_investigation", IntentCategory.ANOMALY_INVESTIGATION),
        ("segmentation_and_clustering", IntentCategory.SEGMENTATION_AND_CLUSTERING),
        ("ranking", IntentCategory.RANKING),
        ("exploratory_analysis", IntentCategory.EXPLORATORY_ANALYSIS),
        ("unsupported_or_ambiguous", IntentCategory.UNSUPPORTED_OR_AMBIGUOUS),
    ],
)
async def test_intent_classification_all_categories(intent_str: str, expected_enum: IntentCategory):
    mock_resp = {
        "primary_intent": intent_str,
        "confidence": 0.9,
        "metrics": [],
        "dimensions": [],
        "time_references": [],
        "filters": [],
        "expected_output_type": "table",
        "relevant_capabilities": ["duckdb_analytics"],
        "is_ambiguous": (intent_str == "unsupported_or_ambiguous"),
    }
    client = MockGroqClient([mock_resp])
    classifier = IntentClassifier(client)
    res = await classifier.classify_intent("Test query", "context")
    assert res.primary_intent == expected_enum


@pytest.mark.asyncio
async def test_intent_classification_ambiguous_question():
    mock_resp = {
        "primary_intent": "unsupported_or_ambiguous",
        "confidence": 0.3,
        "metrics": [],
        "dimensions": [],
        "time_references": [],
        "filters": [],
        "expected_output_type": "table",
        "relevant_capabilities": [],
        "is_ambiguous": True,
        "ambiguity_reason": "Growth could mean revenue growth or order count growth.",
        "candidate_interpretations": ["Revenue growth over time", "Order volume growth over time"],
        "clarification_question": "Did you mean revenue growth or order volume growth?",
    }
    client = MockGroqClient([mock_resp])
    classifier = IntentClassifier(client)
    res = await classifier.classify_intent("Show growth", "context")

    assert res.primary_intent == IntentCategory.UNSUPPORTED_OR_AMBIGUOUS
    assert res.clarification.required is True
    assert "revenue growth" in res.clarification.reason.lower()
    assert len(res.clarification.candidate_interpretations) == 2


# ==============================================================================
# 4. Plan Validation Tests
# ==============================================================================

def test_plan_validator_accepts_valid_multistep_plan(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Why did revenue decrease in September?",
        intent=IntentCategory.ANOMALY_INVESTIGATION,
        confidence=0.9,
        requires_clarification=False,
        mapped_metrics=[
            SemanticColumnMapping(user_term="revenue", mapped_column="revenue", confidence=1.0, reasoning="Exact match"),
            SemanticColumnMapping(user_term="cost", mapped_column="cost", confidence=1.0, reasoning="Exact match"),
        ],
        mapped_dimensions=[
            SemanticColumnMapping(user_term="category", mapped_column="category", confidence=1.0, reasoning="Exact match"),
            SemanticColumnMapping(user_term="order_date", mapped_column="order_date", confidence=1.0, reasoning="Exact match"),
        ],
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Aggregate monthly revenue trajectory",
                operation_type=PlanOperationType.TIME_SERIES,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"date_column": "order_date", "metric_column": "revenue", "interval": "monthly"},
                depends_on=[],
                expected_output="Monthly aggregated revenue time-series",
            ),
            PlanStep(
                step_number=2,
                step_id="step_2",
                description="Compare revenue by category in September",
                operation_type=PlanOperationType.COMPARE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"metric_column": "revenue", "group_column": "category"},
                depends_on=["step_1"],
                expected_output="Category revenue breakdown",
            ),
            PlanStep(
                step_number=3,
                step_id="step_3",
                description="Detect revenue anomalies using Isolation Forest",
                operation_type=PlanOperationType.DETECT_ANOMALIES,
                target_engine=ExecutionEngine.SCIKIT_LEARN,
                parameters={"algorithm": "isolation_forest", "features": ["revenue", "cost"]},
                depends_on=["step_2"],
                expected_output="Detected outlier order records",
            ),
        ],
        expected_outputs=["Identified segments driving decrease", "Identified anomaly transactions"],
        assumptions=["Decreased revenue correlates with volume decrease"],
        warnings=[],
        limitations=["Only historical observations present"],
    )

    result = validator.validate_plan(plan)
    assert result.valid is True
    assert result.errors == []


def test_plan_validator_rejects_nonexistent_column(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Test query",
        intent=IntentCategory.AGGREGATION,
        confidence=0.9,
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Sum fictitious column",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"function": "sum", "column": "fictitious_column"},
                depends_on=[],
                expected_output="Sum",
            )
        ],
    )

    result = validator.validate_plan(plan)
    assert result.valid is False
    assert any("Nonexistent column 'fictitious_column'" in err for err in result.errors)


def test_plan_validator_rejects_type_incompatibility(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    # Attempting to sum a categorical column
    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Sum category",
        intent=IntentCategory.AGGREGATION,
        confidence=0.9,
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Sum category string",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"function": "sum", "column": "category"},
                depends_on=[],
                expected_output="Sum",
            )
        ],
    )

    result = validator.validate_plan(plan)
    assert result.valid is False
    assert any("must be numeric" in err for err in result.errors)


def test_plan_validator_rejects_forward_or_invalid_dependencies(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Test deps",
        intent=IntentCategory.AGGREGATION,
        confidence=0.9,
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Step 1 depends on future step_2",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"function": "count"},
                depends_on=["step_2"],  # Forward reference!
                expected_output="Count",
            ),
            PlanStep(
                step_number=2,
                step_id="step_2",
                description="Step 2",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"function": "count"},
                depends_on=[],
                expected_output="Count",
            ),
        ],
    )

    result = validator.validate_plan(plan)
    assert result.valid is False
    assert any("depends on 'step_2', which is either a forward reference" in err for err in result.errors)


def test_plan_validator_rejects_sql_injection(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="SELECT * FROM users; DROP TABLE orders;",
        intent=IntentCategory.AGGREGATION,
        confidence=0.9,
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Malicious step",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"function": "count"},
                expected_output="output",
            )
        ],
    )

    result = validator.validate_plan(plan)
    assert result.valid is False
    assert any("Forbidden SQL or Python code pattern" in err for err in result.errors)


def test_plan_validator_rejects_python_code_injection(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Clean revenue",
        intent=IntentCategory.AGGREGATION,
        confidence=0.9,
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Execute custom code: import os; os.system('ls')",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"function": "count"},
                expected_output="output",
            )
        ],
    )

    result = validator.validate_plan(plan)
    assert result.valid is False
    assert any("Forbidden SQL or Python code pattern" in err for err in result.errors)


# ==============================================================================
# 5. LLM Client Reliability Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_groq_missing_api_key():
    settings = Settings(GROQ_API_KEY=None)
    client = GroqClient(settings=settings)

    with pytest.raises(LLMConfigurationException) as exc_info:
        await client.generate([{"role": "user", "content": "hi"}])
    assert "Groq API key is not configured" in str(exc_info.value)


@pytest.mark.asyncio
async def test_groq_invalid_json_handling():
    # If LLM returns plain text instead of requested JSON
    client = MockGroqClient(["This is not valid json!"])
    with pytest.raises(LLMParseException) as exc_info:
        await client.generate(
            [{"role": "user", "content": "hi"}],
            response_format={"type": "json_object"},
        )
    assert "invalid JSON" in str(exc_info.value)


@pytest.mark.asyncio
async def test_groq_markdown_codeblock_cleaning():
    markdown_wrapped_json = "```json\n{\"primary_intent\": \"aggregation\"}\n```"
    client = MockGroqClient([markdown_wrapped_json])
    res = await client.generate(
        [{"role": "user", "content": "hi"}],
        response_format={"type": "json_object"},
    )
    assert res.parsed_json == {"primary_intent": "aggregation"}


# ==============================================================================
# 6. Planning Orchestrator & End-to-End API Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_investigation_planner_end_to_end(sample_metadata: DatasetMetadata, sample_profile: DatasetProfile):
    # Setup mock store
    class MockStore:
        def get_metadata(self, ds_id: str):
            return sample_metadata if ds_id == "test-dataset-123" else None

        def get_profile(self, ds_id: str):
            return sample_profile if ds_id == "test-dataset-123" else None

    # Step 1 intent response, Step 2 plan response
    mock_intent = {
        "primary_intent": "trend_analysis",
        "confidence": 0.95,
        "metrics": ["revenue"],
        "dimensions": ["category"],
        "time_references": ["2026"],
        "filters": [],
        "expected_output_type": "time_series",
        "relevant_capabilities": ["duckdb_analytics"],
        "is_ambiguous": False,
    }
    mock_plan = {
        "analytical_operations": ["time_series"],
        "required_execution_engines": ["duckdb"],
        "time_range": "2026",
        "steps": [
            {
                "step_number": 1,
                "step_id": "step_1",
                "description": "Monthly revenue over time",
                "operation_type": "time_series",
                "target_engine": "duckdb",
                "parameters": {"date_column": "order_date", "metric_column": "revenue", "interval": "monthly"},
                "depends_on": [],
                "expected_output": "Monthly revenue series",
            }
        ],
        "expected_outputs": ["Monthly trend"],
        "assumptions": ["Order date is UTC"],
        "warnings": [],
        "limitations": [],
    }

    groq_client = MockGroqClient([mock_intent, mock_plan])
    planner = InvestigationPlanner(metadata_store=MockStore(), groq_client=groq_client)

    response = await planner.generate_plan("test-dataset-123", "How did sales change over time?")

    assert response.success is True
    assert response.dataset_id == "test-dataset-123"
    assert response.execution_status == "not_executed"
    assert response.validation.valid is True
    assert response.plan.intent == IntentCategory.TREND_ANALYSIS
    assert len(response.plan.steps) == 1
    assert response.plan.steps[0].operation_type == PlanOperationType.TIME_SERIES
    assert response.llm_metadata is not None
    assert response.llm_metadata.total_tokens == 300  # 150 + 150 from 2 mock calls


def test_planning_api_endpoint(client: TestClient, isolated_service):
    # Ingest a sample dataset
    csv_content = b"order_id,order_date,revenue,cost,category,region\n1,2026-01-01,100,50,Electronics,North\n2,2026-02-01,200,80,Apparel,South\n"
    upload_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("sales.csv", csv_content, "text/csv")},
    )
    assert upload_res.status_code == 201
    dataset_id = upload_res.json()["metadata"]["dataset_id"]

    # Mock the planner for the test client
    mock_intent = {
        "primary_intent": "aggregation",
        "confidence": 0.92,
        "metrics": ["revenue"],
        "dimensions": ["category"],
        "time_references": [],
        "filters": [],
        "expected_output_type": "table",
        "relevant_capabilities": ["duckdb_analytics"],
        "is_ambiguous": False,
    }
    mock_plan = {
        "analytical_operations": ["aggregate"],
        "required_execution_engines": ["duckdb"],
        "steps": [
            {
                "step_number": 1,
                "step_id": "step_1",
                "description": "Sum revenue by category",
                "operation_type": "aggregate",
                "target_engine": "duckdb",
                "parameters": {"function": "sum", "column": "revenue", "group_by": ["category"]},
                "depends_on": [],
                "expected_output": "Category revenue sums",
            }
        ],
        "expected_outputs": ["Total revenue grouped by category"],
        "assumptions": [],
        "warnings": [],
        "limitations": [],
    }

    from app.api.v1.endpoints.planning import get_investigation_planner
    from app.main import app

    mock_groq = MockGroqClient([mock_intent, mock_plan])
    custom_planner = InvestigationPlanner(metadata_store=isolated_service.metadata_store, groq_client=mock_groq)

    app.dependency_overrides[get_investigation_planner] = lambda: custom_planner

    res = client.post(
        f"/api/v1/datasets/{dataset_id}/plan",
        json={"question": "What is the total sales by product category?"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["execution_status"] == "not_executed"
    assert data["plan"]["intent"] == "aggregation"
    assert len(data["plan"]["steps"]) == 1
    assert data["validation"]["valid"] is True


def test_planning_api_question_validation(client: TestClient):
    # Test question too short
    res1 = client.post(
        "/api/v1/datasets/any-id/plan",
        json={"question": "hi"},
    )
    assert res1.status_code == 422

    # Test question too long
    res2 = client.post(
        "/api/v1/datasets/any-id/plan",
        json={"question": "a" * 501},
    )
    assert res2.status_code == 422


def test_planning_api_dataset_not_found(client: TestClient):
    res = client.post(
        "/api/v1/datasets/00000000-0000-0000-0000-000000000000/plan",
        json={"question": "Show total revenue by category"},
    )
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "DATASET_NOT_FOUND"


# ==============================================================================
# 7. Sprint 4 Closure Correction Tests
# ==============================================================================

def test_plan_validator_rejects_unmapped_column_consistency(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    # Step references 'revenue' and 'cost', but 'cost' is omitted from mapped_metrics
    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Compare revenue and cost",
        intent=IntentCategory.AGGREGATION,
        confidence=0.9,
        mapped_metrics=[
            SemanticColumnMapping(user_term="revenue", mapped_column="revenue", confidence=1.0, reasoning="Exact match")
            # 'cost' is NOT mapped
        ],
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Sum unmapped cost",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"function": "sum", "column": "cost"},
                depends_on=[],
                expected_output="Cost sum",
            )
        ],
    )

    res = validator.validate_plan(plan)
    assert res.valid is False
    assert any("Column mapping inconsistency" in err and "cost" in err for err in res.errors)


def test_plan_validator_rejects_unexpected_extra_parameters(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Sum revenue",
        intent=IntentCategory.AGGREGATION,
        confidence=0.9,
        mapped_metrics=[
            SemanticColumnMapping(user_term="revenue", mapped_column="revenue", confidence=1.0, reasoning="Exact match")
        ],
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Sum revenue with unexpected parameter",
                operation_type=PlanOperationType.AGGREGATE,
                target_engine=ExecutionEngine.DUCKDB,
                # 'custom_sql_clause' is an unexpected forbidden extra parameter
                parameters={"function": "sum", "column": "revenue", "custom_sql_clause": "WHERE 1=1"},
                depends_on=[],
                expected_output="Sum",
            )
        ],
    )

    res = validator.validate_plan(plan)
    assert res.valid is False
    assert any("Extra inputs are not permitted" in err or "custom_sql_clause" in err for err in res.errors)


def test_plan_validator_rejects_malformed_parameter_bounds(sample_columns: List[ColumnProfile]):
    validator = PlanValidator(sample_columns)

    plan = InvestigationPlan(
        plan_id="p1",
        dataset_id="ds1",
        original_question="Rank products",
        intent=IntentCategory.RANKING,
        confidence=0.9,
        mapped_metrics=[
            SemanticColumnMapping(user_term="revenue", mapped_column="revenue", confidence=1.0, reasoning="Exact match")
        ],
        steps=[
            PlanStep(
                step_number=1,
                step_id="step_1",
                description="Rank products with negative top_n",
                operation_type=PlanOperationType.RANK,
                target_engine=ExecutionEngine.DUCKDB,
                parameters={"order_by": "revenue", "top_n": -5},  # Invalid ge=1 constraint
                depends_on=[],
                expected_output="Top products",
            )
        ],
    )

    res = validator.validate_plan(plan)
    assert res.valid is False
    assert any("top_n" in err for err in res.errors)


@pytest.mark.asyncio
async def test_intent_classification_metric_decrease_is_trend_not_anomaly():
    # Model mistakenly proposes anomaly_investigation for a metric decrease
    mock_resp = {
        "primary_intent": "anomaly_investigation",
        "confidence": 0.9,
        "metrics": ["revenue"],
        "dimensions": [],
        "time_references": ["September"],
        "filters": [],
        "expected_output_type": "time_series",
        "relevant_capabilities": ["duckdb_analytics"],
        "is_ambiguous": False,
    }
    client = MockGroqClient([mock_resp])
    classifier = IntentClassifier(client)
    res = await classifier.classify_intent("Why did revenue decrease in September?", "context")

    # System must refine primary intent to trend_analysis, preserving anomaly_detection as capability
    assert res.primary_intent == IntentCategory.TREND_ANALYSIS
    assert "anomaly_detection" in res.relevant_capabilities


@pytest.mark.asyncio
async def test_intent_classification_explicit_anomaly_remains_anomaly():
    mock_resp = {
        "primary_intent": "anomaly_investigation",
        "confidence": 0.95,
        "metrics": ["revenue"],
        "dimensions": [],
        "time_references": [],
        "filters": [],
        "expected_output_type": "anomalies",
        "relevant_capabilities": ["anomaly_detection"],
        "is_ambiguous": False,
    }
    client = MockGroqClient([mock_resp])
    classifier = IntentClassifier(client)
    res = await classifier.classify_intent("Find unusual outliers in revenue", "context")

    # Explicit anomaly query stays anomaly_investigation
    assert res.primary_intent == IntentCategory.ANOMALY_INVESTIGATION


@pytest.mark.asyncio
async def test_temporal_ambiguity_triggers_clarification_on_multi_year_dataset(sample_metadata: DatasetMetadata):
    # Multi-year dataset (2024 and 2026 present in date column samples)
    cols = [
        ColumnProfile(
            name="order_date",
            inferred_type="datetime",
            null_count=0,
            null_percentage=0.0,
            non_null_count=100,
            unique_count=90,
            duplicate_count=10,
            candidate_datetime=True,
            categorical_summary=CategoricalSummary(
                top_values=[
                    CategoricalValueFrequency(value="2024-09-01", count=50, percentage=50.0),
                    CategoricalValueFrequency(value="2026-09-01", count=50, percentage=50.0),
                ]
            ),
        ),
        ColumnProfile(
            name="revenue",
            inferred_type="numeric",
            null_count=0,
            null_percentage=0.0,
            non_null_count=100,
            unique_count=90,
            duplicate_count=10,
            numeric_summary=NumericSummary(mean=100.0, median=100.0, min=1.0, max=200.0),
        ),
    ]
    profile = DatasetProfile(dataset_id="multi-year-ds", duplicate_rows_count=0, duplicate_rows_percentage=0.0, columns=cols, warnings=[])

    class MultiYearStore:
        def get_metadata(self, ds_id: str):
            return sample_metadata

        def get_profile(self, ds_id: str):
            return profile

    mock_intent = {
        "primary_intent": "trend_analysis",
        "confidence": 0.9,
        "metrics": ["revenue"],
        "dimensions": ["order_date"],
        "time_references": ["September"],
        "filters": [],
        "expected_output_type": "time_series",
        "relevant_capabilities": ["duckdb_analytics"],
        "is_ambiguous": False,
    }
    groq_client = MockGroqClient([mock_intent])
    planner = InvestigationPlanner(metadata_store=MultiYearStore(), groq_client=groq_client)

    # Question mentions September without year
    res = await planner.generate_plan("multi-year-ds", "Why did revenue decrease in September?")

    assert res.plan.requires_clarification is True
    assert "multiple years" in res.plan.clarification.reason.lower()
    assert "2024" in res.plan.clarification.clarification_question
    assert "2026" in res.plan.clarification.clarification_question


@pytest.mark.asyncio
async def test_temporal_inference_single_year_dataset(sample_metadata: DatasetMetadata, sample_profile: DatasetProfile):
    # Single-year dataset (orders_q3.csv with 2026 upload timestamp)
    class SingleYearStore:
        def get_metadata(self, ds_id: str):
            return sample_metadata  # original_filename="orders_q3.csv"

        def get_profile(self, ds_id: str):
            return sample_profile

    mock_intent = {
        "primary_intent": "trend_analysis",
        "confidence": 0.95,
        "metrics": ["revenue"],
        "dimensions": ["order_date"],
        "time_references": ["September"],
        "filters": [],
        "expected_output_type": "time_series",
        "relevant_capabilities": ["duckdb_analytics"],
        "is_ambiguous": False,
    }
    mock_plan = {
        "analytical_operations": ["time_series"],
        "required_execution_engines": ["duckdb"],
        "steps": [
            {
                "step_number": 1,
                "step_id": "step_1",
                "description": "Monthly revenue",
                "operation_type": "time_series",
                "target_engine": "duckdb",
                "parameters": {"date_column": "order_date", "metric_column": "revenue", "interval": "monthly"},
                "depends_on": [],
                "expected_output": "Series",
            }
        ],
        "expected_outputs": ["Output"],
        "assumptions": ["Inferred 2026 as single year in dataset"],
        "warnings": [],
        "limitations": [],
    }
    groq_client = MockGroqClient([mock_intent, mock_plan])
    planner = InvestigationPlanner(metadata_store=SingleYearStore(), groq_client=groq_client)

    res = await planner.generate_plan("test-dataset-123", "Why did revenue decrease in September?")
    assert res.plan.requires_clarification is False
    # Verify categorized assumptions
    assumptions = res.plan.assumptions
    assert any(a.category == AssumptionCategory.VERIFIED for a in assumptions)
    assert any(a.category == AssumptionCategory.UNVERIFIED for a in assumptions)
    assert any("timezone" in a.statement.lower() for a in assumptions)

