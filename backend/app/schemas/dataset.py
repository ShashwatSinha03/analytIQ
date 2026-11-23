"""Schemas for dataset metadata, listings, and deletion operations."""

from typing import List, Optional
from pydantic import BaseModel, Field


class DatasetMetadata(BaseModel):
    """Metadata representing an uploaded and cataloged dataset."""

    dataset_id: str = Field(..., description="Unique generated identifier for the dataset (UUID4)")
    original_filename: str = Field(..., description="Original filename provided during upload")
    file_format: str = Field(..., description="Dataset format, 'csv' or 'xlsx'")
    file_size_bytes: int = Field(..., description="Total size of the raw uploaded file in bytes")
    upload_timestamp: str = Field(..., description="ISO 8601 UTC timestamp of the upload")
    row_count: int = Field(..., description="Total number of data rows in the dataset")
    column_count: int = Field(..., description="Total number of columns in the dataset")
    selected_sheet: Optional[str] = Field(
        default=None,
        description="Active sheet name if the dataset is an Excel spreadsheet",
    )


class DatasetListResponse(BaseModel):
    """Response schema for listing available datasets."""

    total: int = Field(..., description="Total count of ingested datasets")
    datasets: List[DatasetMetadata] = Field(default_factory=list, description="List of dataset metadata")


class DeleteDatasetResponse(BaseModel):
    """Response schema returned upon dataset deletion."""

    success: bool = Field(True, description="Indicates whether deletion succeeded")
    message: str = Field(..., description="Descriptive status message")
    dataset_id: str = Field(..., description="Identifier of the deleted dataset")
