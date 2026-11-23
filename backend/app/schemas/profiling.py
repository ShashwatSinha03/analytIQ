"""Schemas for dataset and column-level profiling results."""

from typing import List, Optional
from pydantic import BaseModel, Field
from app.schemas.dataset import DatasetMetadata


class CategoricalValueFrequency(BaseModel):
    """Frequency count and distribution percentage for a distinct categorical value."""

    value: str = Field(..., description="String representation of the distinct value")
    count: int = Field(..., description="Number of occurrences")
    percentage: float = Field(..., description="Percentage of total non-null values (0-100)")


class CategoricalSummary(BaseModel):
    """Categorical distribution summary."""

    top_values: List[CategoricalValueFrequency] = Field(
        default_factory=list,
        description="Top frequent values capped at configured limit",
    )
    is_high_cardinality: bool = Field(
        default=False,
        description="Flag indicating if the column has high cardinality relative to row count",
    )


class NumericSummary(BaseModel):
    """Descriptive statistics for numeric columns."""

    mean: Optional[float] = Field(None, description="Arithmetic mean")
    median: Optional[float] = Field(None, description="Median (50th percentile)")
    std: Optional[float] = Field(None, description="Standard deviation")
    min: Optional[float] = Field(None, description="Minimum numeric value")
    max: Optional[float] = Field(None, description="Maximum numeric value")
    q25: Optional[float] = Field(None, description="First quartile (25th percentile)")
    q75: Optional[float] = Field(None, description="Third quartile (75th percentile)")


class QualityWarning(BaseModel):
    """Evidence-based data quality warning."""

    code: str = Field(..., description="Machine-readable warning code, e.g. HIGH_MISSING_VALUES")
    severity: str = Field(..., description="Severity level: 'info', 'warning', or 'error'")
    column: Optional[str] = Field(None, description="Associated column name if warning is column-specific")
    message: str = Field(..., description="Human-readable explanation with evidence")


class ColumnProfile(BaseModel):
    """Comprehensive statistical profile for a single dataset column."""

    name: str = Field(..., description="Column header name")
    inferred_type: str = Field(
        ...,
        description="Inferred analytical data type: 'numeric', 'categorical', 'datetime', 'boolean', or 'text'",
    )
    null_count: int = Field(..., description="Count of missing/null values")
    null_percentage: float = Field(..., description="Percentage of missing values (0-100)")
    non_null_count: int = Field(..., description="Count of present/non-null values")
    unique_count: int = Field(..., description="Count of distinct unique values")
    duplicate_count: int = Field(..., description="Count of duplicate occurrences (non-null - unique)")
    candidate_datetime: bool = Field(
        default=False,
        description="Whether this column is an inferred datetime candidate",
    )
    candidate_identifier: bool = Field(
        default=False,
        description="Whether this column is an inferred unique identifier/key candidate",
    )
    numeric_summary: Optional[NumericSummary] = Field(
        default=None,
        description="Descriptive statistics if column is numeric",
    )
    categorical_summary: Optional[CategoricalSummary] = Field(
        default=None,
        description="Distribution statistics if column is categorical or text",
    )


class DatasetProfile(BaseModel):
    """Complete profiling report for a dataset."""

    dataset_id: str = Field(..., description="Unique dataset identifier")
    duplicate_rows_count: int = Field(..., description="Total count of exact duplicate rows")
    duplicate_rows_percentage: float = Field(..., description="Percentage of rows that are duplicates")
    columns: List[ColumnProfile] = Field(default_factory=list, description="Per-column profile statistics")
    warnings: List[QualityWarning] = Field(default_factory=list, description="Data-quality diagnostics and warnings")


class DatasetDetailResponse(BaseModel):
    """Combined response model containing dataset metadata and its statistical profile."""

    metadata: DatasetMetadata = Field(..., description="Dataset metadata")
    profile: DatasetProfile = Field(..., description="Calculated statistical and quality profile")
