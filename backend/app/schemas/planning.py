"""Pydantic schemas and contracts for AI Question Understanding and Planning."""

from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.schemas.analytics import (
    AggregationFunction,
    CorrelationMethod,
    FilterOperator,
    RankingMethod,
    SortDirection,
    TimeInterval,
)
from app.schemas.ml import AnomalyAlgorithm, ClusteringAlgorithm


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


class AssumptionCategory(str, Enum):
    """Classification of analytical assumptions."""
    VERIFIED = "verified"
    INFERRED = "inferred"
    UNVERIFIED = "unverified"


class PlanAssumption(BaseModel):
    """Structured analytical assumption with verified, inferred, or unverified classification."""
    statement: str = Field(..., description="Analytical assumption description")
    category: AssumptionCategory = Field(
        default=AssumptionCategory.INFERRED,
        description="Confidence category: verified (backed by metadata), inferred (derived from context), or unverified",
    )
    evidence: Optional[str] = Field(
        default=None,
        description="Dataset metadata evidence supporting this assumption if verified/inferred",
    )


# ==============================================================================
# Strict Parameter Schemas for Plan Operations (Security Allowlist Boundary)
# ==============================================================================

class AggregateParameters(BaseModel):
    """Strict parameters for 'aggregate' operation."""
    function: AggregationFunction = Field(..., description="Aggregation operation")
    column: Optional[str] = Field(default=None, description="Column to aggregate")
    group_by: Optional[List[str]] = Field(default=None, description="Categorical or discrete grouping columns")
    model_config = ConfigDict(extra="forbid")


class FilterParameters(BaseModel):
    """Strict parameters for 'filter' operation."""
    column: str = Field(..., description="Target dataset column")
    operator: FilterOperator = Field(..., description="Comparison operator")
    value: Optional[Union[str, int, float, bool, List[Any]]] = Field(default=None, description="Comparison value")
    model_config = ConfigDict(extra="forbid")


class TimeSeriesParameters(BaseModel):
    """Strict parameters for 'time_series' operation."""
    date_column: str = Field(..., description="Datetime column to bucket")
    interval: TimeInterval = Field(..., description="Time interval: daily, weekly, monthly, quarterly, yearly")
    metric_column: Optional[str] = Field(default=None, description="Metric column to track over time")
    function: Optional[AggregationFunction] = Field(default=AggregationFunction.SUM, description="Aggregation function")
    model_config = ConfigDict(extra="forbid")


class CompareParameters(BaseModel):
    """Strict parameters for 'compare' operation."""
    metric_column: str = Field(..., description="Continuous numeric metric to compare")
    group_column: str = Field(..., description="Categorical dimension defining cohorts")
    model_config = ConfigDict(extra="forbid")


class CorrelateParameters(BaseModel):
    """Strict parameters for 'correlate' operation."""
    x_column: str = Field(..., description="First continuous numeric metric")
    y_column: str = Field(..., description="Second continuous numeric metric")
    method: Optional[CorrelationMethod] = Field(
        default=CorrelationMethod.PEARSON,
        description="Correlation calculation method",
    )
    model_config = ConfigDict(extra="forbid")


class RankParameters(BaseModel):
    """Strict parameters for 'rank' operation."""
    order_by: str = Field(..., description="Column or alias to order by")
    direction: Optional[SortDirection] = Field(default=SortDirection.DESC, description="Ranking direction")
    top_n: int = Field(default=5, ge=1, le=1000, description="Top-N cutoff threshold")
    partition_by: Optional[List[str]] = Field(default=None, description="Grouping partitions for window ranking")
    ranking_method: Optional[RankingMethod] = Field(default=RankingMethod.DENSE_RANK, description="Window rank function")
    model_config = ConfigDict(extra="forbid")


class AnomalyParameters(BaseModel):
    """Strict parameters for 'detect_anomalies' operation."""
    algorithm: AnomalyAlgorithm = Field(
        default=AnomalyAlgorithm.ISOLATION_FOREST,
        description="Algorithm: isolation_forest or robust_zscore",
    )
    features: Optional[List[str]] = Field(default=None, description="Numeric and low-cardinality features to evaluate")
    contamination: Optional[float] = Field(default=0.05, ge=0.001, le=0.5, description="Expected contamination proportion")
    z_score_threshold: Optional[float] = Field(default=3.0, ge=1.0, le=10.0, description="Outlier threshold for robust zscore")
    model_config = ConfigDict(extra="forbid")


class ClusterParameters(BaseModel):
    """Strict parameters for 'cluster' operation."""
    algorithm: ClusteringAlgorithm = Field(
        default=ClusteringAlgorithm.KMEANS,
        description="Clustering algorithm: kmeans or dbscan",
    )
    features: Optional[List[str]] = Field(default=None, description="Feature columns for clustering")
    k: Optional[int] = Field(default=3, ge=2, le=20, description="Number of clusters for K-Means")
    eps: Optional[float] = Field(default=0.5, ge=0.01, le=100.0, description="Neighborhood radius for DBSCAN")
    min_samples: Optional[int] = Field(default=5, ge=1, le=500, description="Minimum samples per core for DBSCAN")
    model_config = ConfigDict(extra="forbid")


OPERATION_PARAMETER_SCHEMAS = {
    PlanOperationType.AGGREGATE: AggregateParameters,
    PlanOperationType.FILTER: FilterParameters,
    PlanOperationType.TIME_SERIES: TimeSeriesParameters,
    PlanOperationType.COMPARE: CompareParameters,
    PlanOperationType.CORRELATE: CorrelateParameters,
    PlanOperationType.RANK: RankParameters,
    PlanOperationType.DETECT_ANOMALIES: AnomalyParameters,
    PlanOperationType.CLUSTER: ClusterParameters,
}


# ==============================================================================
# Semantic Mapping & Planning Schemas
# ==============================================================================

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
    assumptions: List[PlanAssumption] = Field(
        default_factory=list,
        description="Categorized analytical assumptions (verified, inferred, or unverified)",
    )
    warnings: List[str] = Field(default_factory=list, description="Data quality or methodology warnings")
    limitations: List[str] = Field(default_factory=list, description="Known analytical limitations of the approach")

    @field_validator("assumptions", mode="before")
    @classmethod
    def assemble_assumptions(cls, v: Any) -> List[Any]:
        """Convert string assumptions or dictionary assumptions to PlanAssumption models."""
        if not isinstance(v, list):
            return []
        formatted = []
        for item in v:
            if isinstance(item, str):
                formatted.append(PlanAssumption(statement=item, category=AssumptionCategory.INFERRED))
            elif isinstance(item, dict):
                formatted.append(item)
            elif isinstance(item, PlanAssumption):
                formatted.append(item)
        return formatted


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
