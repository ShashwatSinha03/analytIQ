"""Pydantic schemas and contracts for autonomous investigation, evidence collection, and verification."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.schemas.planning import (
    ExecutionEngine,
    InvestigationPlan,
    PlanOperationType,
)


class InvestigationStatus(str, Enum):
    """Lifecycle states for an autonomous data investigation."""
    PENDING = "pending"
    PLANNING = "planning"
    VALIDATING = "validating"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepExecutionStatus(str, Enum):
    """Execution status for an individual analytical plan step."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class FindingCategory(str, Enum):
    """Categorization of an analytical or statistical finding."""
    DIRECT_OBSERVATION = "direct_observation"
    STATISTICAL_RELATIONSHIP = "statistical_relationship"
    ANOMALY = "anomaly"
    CLUSTER_PROFILE = "cluster_profile"
    COMPARISON = "comparison"
    HYPOTHESIS = "hypothesis"


class VerificationStatus(str, Enum):
    """Evidence verification status for an empirical finding."""
    VERIFIED = "verified"
    PARTIALLY_VERIFIED = "partially_verified"
    REJECTED = "rejected"


class StepExecutionRecord(BaseModel):
    """Execution telemetry and status record for a single plan step."""
    step_id: str = Field(..., description="Unique step identifier matching plan step_id")
    step_number: int = Field(..., ge=1, description="Sequential 1-based order index")
    operation_type: PlanOperationType = Field(..., description="Analytical or ML operation executed")
    target_engine: ExecutionEngine = Field(..., description="Target execution engine")
    status: StepExecutionStatus = Field(default=StepExecutionStatus.PENDING, description="Execution status")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Validated parameters passed to engine")
    started_at: Optional[str] = Field(default=None, description="ISO 8601 start timestamp")
    completed_at: Optional[str] = Field(default=None, description="ISO 8601 completion timestamp")
    duration_ms: Optional[float] = Field(default=None, description="Execution duration in milliseconds")
    error_message: Optional[str] = Field(default=None, description="Error detail if step execution failed")
    evidence_ids: List[str] = Field(default_factory=list, description="IDs of evidence produced by this step")


class EvidenceRecord(BaseModel):
    """Traceable, immutable empirical evidence record derived from deterministic engine outputs."""
    evidence_id: str = Field(..., description="Unique evidence UUID")
    investigation_id: str = Field(..., description="Associated investigation identifier")
    step_id: str = Field(..., description="Associated plan step identifier")
    operation_type: str = Field(..., description="Operation type that produced this evidence")
    source_dataset_id: str = Field(..., description="Source dataset identifier")
    referenced_columns: List[str] = Field(default_factory=list, description="Dataset columns inspected or queried")
    applied_filters: List[Dict[str, Any]] = Field(default_factory=list, description="Filters applied during execution")
    aggregations_and_groupings: Dict[str, Any] = Field(
        default_factory=dict,
        description="Aggregations, group-by, time-intervals, or window rankings used",
    )
    result_summary: Dict[str, Any] = Field(
        default_factory=dict,
        description="Structured key results, aggregates, metric values, or preview rows",
    )
    sample_size: int = Field(..., ge=0, description="Number of dataset observations involved in calculation")
    execution_timestamp: str = Field(..., description="ISO 8601 timestamp of execution")
    execution_duration_ms: float = Field(..., description="Duration of computation in milliseconds")
    warnings: List[str] = Field(default_factory=list, description="Engine or mathematical warnings produced")
    result_provenance: str = Field(..., description="Provenance tag describing engine source, e.g. duckdb_sql")


class FindingRecord(BaseModel):
    """Candidate or verified empirical finding extracted from evidence."""
    finding_id: str = Field(..., description="Unique finding UUID")
    title: str = Field(..., description="Concise statement of empirical finding")
    description: str = Field(..., description="Detailed description with metrics and comparisons")
    category: FindingCategory = Field(..., description="Finding category")
    supporting_evidence_ids: List[str] = Field(
        default_factory=list,
        description="Evidence IDs supporting this finding",
    )
    relevant_metrics: List[str] = Field(default_factory=list, description="Metric names involved in this finding")
    confidence_score: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Confidence score only if statistically justified (e.g. 1 - p_value)",
    )
    limitations: List[str] = Field(default_factory=list, description="Analytical caveats or non-causal warnings")
    verification_status: VerificationStatus = Field(
        default=VerificationStatus.VERIFIED,
        description="Verification state against empirical evidence",
    )
    verification_notes: Optional[str] = Field(
        default=None,
        description="Notes detailing mathematical verification check results",
    )
    requires_further_investigation: bool = Field(
        default=False,
        description="Whether this finding is a hypothesis requiring additional steps",
    )


class InvestigationReport(BaseModel):
    """Structured, evidence-backed comprehensive investigation report."""
    report_id: str = Field(..., description="Unique report UUID")
    investigation_id: str = Field(..., description="Investigation ID")
    dataset_id: str = Field(..., description="Dataset ID")
    dataset_filename: str = Field(..., description="Dataset original filename")
    original_question: str = Field(..., description="User's original analytical question")
    generated_at: str = Field(..., description="ISO 8601 generation timestamp")
    executive_summary: str = Field(..., description="Concise evidence-grounded summary of findings")
    investigation_overview: Dict[str, Any] = Field(
        default_factory=dict,
        description="High-level overview of steps executed, status, and timeline",
    )
    methodology: List[str] = Field(default_factory=list, description="Analytical methodology and engines employed")
    key_findings: List[FindingRecord] = Field(
        default_factory=list,
        description="Verified empirical findings supported by evidence",
    )
    supporting_evidence: List[EvidenceRecord] = Field(
        default_factory=list,
        description="Direct evidence records supporting the report",
    )
    statistical_observations: List[str] = Field(
        default_factory=list,
        description="Direct statistical metrics observed in data",
    )
    anomalies_and_patterns: List[str] = Field(
        default_factory=list,
        description="Identified anomalous records or cluster characteristics",
    )
    limitations_and_assumptions: List[str] = Field(
        default_factory=list,
        description="Methodological limitations and analytical assumptions",
    )
    unanswered_questions: List[str] = Field(
        default_factory=list,
        description="Questions that could not be verified or require external data",
    )
    execution_summary: Dict[str, Any] = Field(
        default_factory=dict,
        description="Summary of step completions, durations, and health",
    )


class InvestigationRecord(BaseModel):
    """Complete, persistent record of an autonomous data investigation."""
    investigation_id: str = Field(..., description="Unique investigation UUID")
    dataset_id: str = Field(..., description="Target dataset identifier")
    question: str = Field(..., description="Original natural language analytical question")
    status: InvestigationStatus = Field(default=InvestigationStatus.PENDING, description="Lifecycle status")
    created_at: str = Field(..., description="ISO 8601 creation timestamp")
    completed_at: Optional[str] = Field(default=None, description="ISO 8601 completion timestamp")
    plan: InvestigationPlan = Field(..., description="Validated investigation plan")
    step_records: List[StepExecutionRecord] = Field(default_factory=list, description="Individual step records")
    evidence: List[EvidenceRecord] = Field(default_factory=list, description="Collected evidence records")
    findings: List[FindingRecord] = Field(default_factory=list, description="Generated and verified findings")
    report: Optional[InvestigationReport] = Field(default=None, description="Generated final investigation report")
    errors: List[str] = Field(default_factory=list, description="Errors encountered during execution")
    warnings: List[str] = Field(default_factory=list, description="Warnings encountered during execution")


# ==============================================================================
# API Request & Response Models
# ==============================================================================

class CreateInvestigationRequest(BaseModel):
    """Payload to initiate an autonomous investigation."""
    question: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Natural language analytical question to investigate",
    )
    plan: Optional[InvestigationPlan] = Field(
        default=None,
        description="Optional pre-generated validated investigation plan. If omitted, will be automatically compiled.",
    )


class InvestigationSummaryResponse(BaseModel):
    """Summary item for listing investigations."""
    investigation_id: str = Field(..., description="Investigation ID")
    dataset_id: str = Field(..., description="Dataset ID")
    question: str = Field(..., description="Original question")
    status: InvestigationStatus = Field(..., description="Current lifecycle status")
    created_at: str = Field(..., description="Creation timestamp")
    completed_at: Optional[str] = Field(default=None, description="Completion timestamp")
    step_count: int = Field(..., description="Total planned steps")
    completed_steps: int = Field(..., description="Successfully executed steps")
    finding_count: int = Field(..., description="Verified findings count")


class InvestigationDetailResponse(BaseModel):
    """Response payload returning detailed investigation status and results."""
    success: bool = Field(True, description="Request status flag")
    investigation: InvestigationRecord = Field(..., description="Complete investigation record")


class InvestigationReportResponse(BaseModel):
    """Response payload returning the generated investigation report."""
    success: bool = Field(True, description="Request status flag")
    report: InvestigationReport = Field(..., description="Generated investigation report")
