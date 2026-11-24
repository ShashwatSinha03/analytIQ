"""Pydantic schemas and contracts for AI Question Understanding and Planning."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class IntentCategory(str, Enum):
    """Supported analytical intent categories."""
    AGGREGATION = "aggregation"
    COMPARISON = "comparison"
    TREND_ANALYSIS = "trend_analysis"
    CORRELATION_ANALYSIS = "correlation_analysis"
    ANOMALY_INVESTIGATION = "anomaly_investigation"
    SEGMENTATION_AND_CLUSTERING = "segmentation_and_clustering"
    RANKING = "ranking"
    EXPLORATORY_ANALYSIS = "exploratory_analysis"
    UNSUPPORTED_OR_AMBIGUOUS = "unsupported_or_ambiguous"


class ExpectedOutputType(str, Enum):
    """Expected output presentation structure for an analytical question."""
    TABLE = "table"
    SINGLE_METRIC = "single_metric"
    TIME_SERIES = "time_series"
    DISTRIBUTION = "distribution"
    CLUSTERS = "clusters"
    ANOMALIES = "anomalies"
    RANKING = "ranking"
    COMPARISON = "comparison"


class PlanOperationType(str, Enum):
    """Supported analytical operation types inside an investigation plan."""
    AGGREGATE = "aggregate"
    FILTER = "filter"
    TIME_SERIES = "time_series"
    COMPARE = "compare"
    CORRELATE = "correlate"
    RANK = "rank"
    DETECT_ANOMALIES = "detect_anomalies"
    CLUSTER = "cluster"


class ExecutionEngine(str, Enum):
    """Execution backends permitted for plan steps."""
    DUCKDB = "duckdb"
    SCIKIT_LEARN = "scikit-learn"
    SCIPY = "scipy"


class SemanticColumnMapping(BaseModel):
    """Semantic mapping from user terminology to dataset column."""
    user_term: str = Field(..., description="Term or expression used in the user's question")
    mapped_column: Optional[str] = Field(None, description="Actual dataset column name or None if unmapped/ambiguous")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Mapping confidence score")
    reasoning: str = Field(..., description="Explanation for this mapping or ambiguity")
    is_ambiguous: bool = Field(default=False, description="Whether multiple candidate columns are plausible")
    candidate_columns: List[str] = Field(default_factory=list, description="Plausible candidate columns if ambiguous")


class PlanClarification(BaseModel):
    """Structured clarification requirement when intent or parameters are ambiguous."""
    required: bool = Field(default=False, description="Whether clarification is necessary before execution")
    reason: Optional[str] = Field(None, description="Explanation of why clarification is needed")
    candidate_interpretations: List[str] = Field(
        default_factory=list,
        description="Plausible interpretations of the ambiguous question",
    )
    clarification_question: Optional[str] = Field(
        None,
        description="Concise, focused question to present to the user",
    )


class PlanStep(BaseModel):
    """A single atomic, machine-executable step in an investigation plan."""
    step_number: int = Field(..., ge=1, description="Sequential 1-based order index")
    step_id: str = Field(..., description="Unique step identifier, e.g. 'step_1'")
    description: str = Field(..., description="Clear explanation of the step's objective")
    operation_type: PlanOperationType = Field(..., description="Type of analytical or ML operation")
    target_engine: ExecutionEngine = Field(..., description="Target execution backend")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Structured parameters for execution")
    depends_on: List[str] = Field(
        default_factory=list,
        description="IDs of previous steps whose outputs or filters feed this step",
    )
    expected_output: str = Field(..., description="Description of the artifact or dataset output produced")


class InvestigationPlan(BaseModel):
    """Structured, validated plan detailing how to investigate an analytical question."""
    plan_id: str = Field(..., description="Unique plan UUID")
    dataset_id: str = Field(..., description="ID of the target dataset")
    original_question: str = Field(..., description="Original user question")
    intent: IntentCategory = Field(..., description="Primary detected analytical intent")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Overall confidence in plan suitability")
    requires_clarification: bool = Field(default=False, description="Flag indicating if user input is required")
    clarification: Optional[PlanClarification] = Field(default=None, description="Details if clarification is needed")
    mapped_metrics: List[SemanticColumnMapping] = Field(
        default_factory=list,
        description="Semantic mappings for metric columns",
    )
    mapped_dimensions: List[SemanticColumnMapping] = Field(
        default_factory=list,
        description="Semantic mappings for dimension columns",
    )
    filters: List[Dict[str, Any]] = Field(default_factory=list, description="Extracted filter constraints")
    time_range: Optional[str] = Field(None, description="Detected temporal scope or range")
    analytical_operations: List[str] = Field(
        default_factory=list,
        description="High-level capabilities required for this investigation",
    )
    required_execution_engines: List[ExecutionEngine] = Field(
        default_factory=list,
        description="Required backend computational engines",
    )
    steps: List[PlanStep] = Field(default_factory=list, description="Ordered investigation steps")
    expected_outputs: List[str] = Field(default_factory=list, description="Final deliverables from the plan")
    assumptions: List[str] = Field(default_factory=list, description="Analytical assumptions made by the planner")
    warnings: List[str] = Field(default_factory=list, description="Data quality or methodology warnings")
    limitations: List[str] = Field(default_factory=list, description="Known analytical limitations of the approach")


class PlanValidationResult(BaseModel):
    """Deterministic validation status of an investigation plan."""
    valid: bool = Field(..., description="True if the plan passed all structural and schema checks")
    errors: List[str] = Field(default_factory=list, description="Validation errors preventing execution")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings or non-fatal remarks")


class LLMMetadata(BaseModel):
    """Metadata regarding LLM inference execution."""
    model: str = Field(..., description="Model identifier used for inference")
    prompt_tokens: Optional[int] = Field(None, description="Tokens consumed by prompt")
    completion_tokens: Optional[int] = Field(None, description="Tokens generated in completion")
    total_tokens: Optional[int] = Field(None, description="Total token consumption")
    latency_seconds: Optional[float] = Field(None, description="Elapsed inference duration in seconds")


class PlanningRequest(BaseModel):
    """Request payload for generating an analytical investigation plan."""
    question: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Natural language analytical question",
    )


class PlanningResponse(BaseModel):
    """Response payload returning a structured analytical investigation plan."""
    success: bool = Field(True, description="Request status flag")
    dataset_id: str = Field(..., description="Target dataset identifier")
    question: str = Field(..., description="User's submitted question")
    plan: InvestigationPlan = Field(..., description="The generated investigation plan")
    validation: PlanValidationResult = Field(..., description="Deterministic validation results for the plan")
    execution_status: str = Field(
        default="not_executed",
        description="Execution state (strictly 'not_executed' in Sprint 4)",
    )
    llm_metadata: Optional[LLMMetadata] = Field(
        default=None,
        description="LLM provider token and execution metadata",
    )
