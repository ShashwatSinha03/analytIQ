"""Pydantic schemas and contracts for the deterministic analytical engine."""

from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, field_validator


class FilterOperator(str, Enum):
    """Supported analytical filter operators."""
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    GREATER_THAN = "greater_than"
    GREATER_THAN_OR_EQUAL = "greater_than_or_equal"
    LESS_THAN = "less_than"
    LESS_THAN_OR_EQUAL = "less_than_or_equal"
    CONTAINS = "contains"
    STARTS_WITH = "starts_with"
    IS_NULL = "is_null"
    IS_NOT_NULL = "is_not_null"
    IN = "in"
    BETWEEN = "between"


class AggregationFunction(str, Enum):
    """Supported aggregation functions."""
    COUNT = "count"
    COUNT_DISTINCT = "count_distinct"
    SUM = "sum"
    AVERAGE = "average"
    MEDIAN = "median"
    MINIMUM = "minimum"
    MAXIMUM = "maximum"
    STANDARD_DEVIATION = "standard_deviation"
    VARIANCE = "variance"

    @classmethod
    def _missing_(cls, value: object) -> Optional["AggregationFunction"]:
        # Support common aliases
        aliases = {
            "avg": cls.AVERAGE,
            "min": cls.MINIMUM,
            "max": cls.MAXIMUM,
            "std": cls.STANDARD_DEVIATION,
            "stddev": cls.STANDARD_DEVIATION,
            "var": cls.VARIANCE,
        }
        if isinstance(value, str):
            lower_val = value.lower()
            if lower_val in aliases:
                return aliases[lower_val]
        return None


class TimeInterval(str, Enum):
    """Supported date bucketing intervals."""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


class CorrelationMethod(str, Enum):
    """Supported statistical correlation and covariance methods."""
    PEARSON = "pearson"
    SPEARMAN = "spearman"
    COVARIANCE = "covariance"


class SortDirection(str, Enum):
    """Sorting directions."""
    ASC = "asc"
    DESC = "desc"


class RankingMethod(str, Enum):
    """Ranking function for windowed group-wise ranking."""
    DENSE_RANK = "dense_rank"
    ROW_NUMBER = "row_number"
    RANK = "rank"


class GroupRanking(BaseModel):
    """Specification for group-wise ranking and top-N filtering using window functions."""
    partition_by: List[str] = Field(..., min_length=1, description="Columns defining the group partitions")
    order_by: str = Field(..., description="Column or aggregation alias to rank rows by")
    direction: SortDirection = Field(default=SortDirection.DESC, description="Ranking direction (desc for highest values first)")
    top_n: int = Field(default=5, ge=1, le=1000, description="Maximum number of top-ranked rows per group partition")
    ranking_method: RankingMethod = Field(
        default=RankingMethod.DENSE_RANK,
        description="Ranking method: dense_rank (ties share rank without gaps), rank (ties share rank with gaps), or row_number (strictly unique)",
    )
    include_rank_column: bool = Field(
        default=True,
        description="Whether to include the computed rank as a column in the output",
    )
    rank_alias: Optional[str] = Field(default="rank", description="Name of the rank column in the result")


class FilterClause(BaseModel):
    """Structured filter condition."""
    column: str = Field(..., description="Target dataset column name")
    operator: FilterOperator = Field(..., description="Comparison operator")
    value: Optional[Union[Any, List[Any]]] = Field(
        default=None,
        description="Filter threshold or literal value (list for 'in' and 'between', None for null checks)",
    )


class AggregationClause(BaseModel):
    """Structured aggregation request."""
    column: Optional[str] = Field(None, description="Column to aggregate (or None/* for count)")
    function: AggregationFunction = Field(..., description="Aggregation operation")
    alias: Optional[str] = Field(None, description="Custom alias for the result column")


class TimeDimension(BaseModel):
    """Time-series grouping specification."""
    column: str = Field(..., description="Date or timestamp column to bucket")
    interval: TimeInterval = Field(..., description="Bucketing interval: daily, weekly, monthly, quarterly, yearly")
    alias: Optional[str] = Field(None, description="Custom output alias (defaults to '{column}_{interval}')")


class SortClause(BaseModel):
    """Sorting order specification."""
    column: str = Field(..., description="Column or alias to sort by")
    direction: SortDirection = Field(default=SortDirection.ASC, description="Ascending or descending order")


class CorrelationRequest(BaseModel):
    """Pairwise correlation or covariance analysis specification."""
    x_column: str = Field(..., description="First continuous numerical column")
    y_column: str = Field(..., description="Second continuous numerical column")
    method: CorrelationMethod = Field(
        default=CorrelationMethod.PEARSON,
        description="Correlation calculation method: pearson, spearman, or covariance",
    )


class StatisticalComparisonRequest(BaseModel):
    """Group-level statistical comparison request."""
    metric_column: str = Field(..., description="Numerical metric to compare")
    group_column: str = Field(..., description="Categorical dimension to group by")


class AnalyticsRequest(BaseModel):
    """Structured analytical request submitted by API consumers."""
    columns: Optional[List[str]] = Field(
        default=None,
        description="Explicit columns to select. If omitted and no aggregations, defaults to all columns.",
    )
    filters: Optional[List[FilterClause]] = Field(default=None, description="Filtering conditions to apply")
    group_by: Optional[List[str]] = Field(default=None, description="Grouping column names")
    aggregations: Optional[List[AggregationClause]] = Field(default=None, description="Aggregation expressions")
    time_dimension: Optional[TimeDimension] = Field(default=None, description="Optional time-based aggregation")
    group_ranking: Optional[GroupRanking] = Field(
        default=None,
        description="Group-wise window ranking to select top-N items within each partition",
    )
    correlation: Optional[CorrelationRequest] = Field(default=None, description="Optional pairwise correlation analysis")
    comparison: Optional[StatisticalComparisonRequest] = Field(default=None, description="Optional group comparison")
    sort_by: Optional[List[SortClause]] = Field(default=None, description="Sort ordering")
    limit: Optional[int] = Field(default=None, ge=1, description="Maximum rows to return")
    offset: Optional[int] = Field(default=0, ge=0, description="Pagination offset")
    timeout_seconds: Optional[float] = Field(
        default=None,
        ge=0.000001,
        le=300.0,
        description="Optional query execution timeout override in seconds",
    )


# ==============================================================================
# Response Schemas
# ==============================================================================

class ColumnSchemaInfo(BaseModel):
    """Column definition and inferred analytical data type."""
    name: str = Field(..., description="Column name")
    inferred_type: str = Field(..., description="Inferred type: numeric, categorical, datetime, boolean, text")
    null_count: int = Field(..., description="Count of missing/null values")
    unique_count: int = Field(..., description="Distinct value count")
    candidate_datetime: bool = Field(False, description="Whether column is a candidate date/time")
    candidate_identifier: bool = Field(False, description="Whether column is an inferred unique key")


class DatasetSchemaResponse(BaseModel):
    """Schema overview for analytical planning."""
    dataset_id: str = Field(..., description="Unique dataset identifier")
    original_filename: str = Field(..., description="Source dataset filename")
    file_format: str = Field(..., description="Source format (csv or xlsx)")
    row_count: int = Field(..., description="Total row count in dataset")
    column_count: int = Field(..., description="Total column count")
    columns: List[ColumnSchemaInfo] = Field(default_factory=list, description="Schema definitions per column")


class DatasetPreviewResponse(BaseModel):
    """Paginated preview of dataset records."""
    dataset_id: str = Field(..., description="Dataset identifier")
    columns: List[str] = Field(..., description="Ordered column names")
    rows: List[Dict[str, Any]] = Field(..., description="Sample row records as key-value dictionaries")
    total_rows: int = Field(..., description="Total row count in full dataset")
    limit: int = Field(..., description="Requested row limit")
    offset: int = Field(..., description="Row offset")


class StatisticalAnalysisResult(BaseModel):
    """Detailed statistical metrics for correlation or group comparisons."""
    analysis_type: str = Field(..., description="Analysis type: correlation, covariance, or group_comparison")
    method: Optional[str] = Field(None, description="Statistical algorithm applied")
    sample_size: int = Field(..., description="Sample size N of valid paired observations")
    coefficient: Optional[float] = Field(None, description="Computed statistical coefficient (or None if undefined)")
    p_value: Optional[float] = Field(None, description="Two-tailed p-value (where applicable)")
    interpretation: str = Field(..., description="Cautious, evidence-based interpretation note (never asserting causation)")


class AnalyticsResponse(BaseModel):
    """Comprehensive analytical execution result with provenance and execution metadata."""
    dataset_id: str = Field(..., description="Analyzed dataset identifier")
    operation_type: str = Field(..., description="Identified analytical operation mode")
    selected_columns: List[str] = Field(default_factory=list, description="Columns requested or projected")
    applied_filters: List[FilterClause] = Field(default_factory=list, description="Filters executed")
    aggregations: List[AggregationClause] = Field(default_factory=list, description="Aggregations computed")
    grouping_dimensions: List[str] = Field(default_factory=list, description="Grouping dimensions applied")
    time_dimension: Optional[TimeDimension] = Field(None, description="Time dimension specification if used")
    group_ranking: Optional[GroupRanking] = Field(None, description="Group ranking specification if applied")
    result_columns: List[str] = Field(default_factory=list, description="Names of all returned result columns")
    result_rows: List[Dict[str, Any]] = Field(default_factory=list, description="Result set data rows")
    total_matching_records: int = Field(..., description="Total underlying dataset records satisfying WHERE filters")
    total_rows: int = Field(..., description="Total matched or grouped rows before pagination limit")
    returned_rows: int = Field(..., description="Number of rows included in this response page")
    applied_limit: int = Field(..., description="Applied pagination row limit")
    applied_offset: int = Field(0, description="Applied pagination row offset")
    execution_duration_ms: float = Field(..., description="Query execution duration in milliseconds")
    warnings: List[str] = Field(default_factory=list, description="Warnings encountered during query planning or execution")
    execution_status: str = Field("success", description="Execution outcome status")
    statistics: Optional[StatisticalAnalysisResult] = Field(None, description="Statistical metrics if analysis requested")

    # Compatibility / Client Aliases
    @property
    def total_rows_analyzed(self) -> int:
        return self.total_matching_records

    @property
    def result_rows_count(self) -> int:
        return self.returned_rows

    @property
    def rows(self) -> List[Dict[str, Any]]:
        return self.result_rows

    model_config = {
        "populate_by_name": True,
        "json_schema_extra": {
            "example": {
                "dataset_id": "ds_123",
                "operation_type": "aggregate",
                "selected_columns": [],
                "applied_filters": [],
                "aggregations": [],
                "grouping_dimensions": [],
                "result_columns": ["total_count"],
                "result_rows": [{"total_count": 100}],
                "total_matching_records": 100,
                "total_rows": 1,
                "returned_rows": 1,
                "applied_limit": 100,
                "applied_offset": 0,
                "execution_duration_ms": 4.2,
                "warnings": [],
                "execution_status": "success",
            }
        },
    }
