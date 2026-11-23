"""Dataset ingestion and retrieval API endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from app.ingestion.service import IngestionService
from app.schemas.dataset import DatasetListResponse, DeleteDatasetResponse
from app.schemas.profiling import DatasetDetailResponse

router = APIRouter(prefix="/datasets", tags=["Datasets"])


def get_ingestion_service() -> IngestionService:
    """Dependency provider for IngestionService."""
    return IngestionService()


@router.post(
    "/upload",
    response_model=DatasetDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and Profile Dataset",
    description="Upload a CSV or Excel (.xlsx) file, persist the original dataset, and generate statistical profile.",
)
async def upload_dataset(
    file: UploadFile = File(..., description="CSV or XLSX dataset file to ingest"),
    sheet_name: Optional[str] = Form(None, description="Optional Excel worksheet name (defaults to first sheet)"),
    service: IngestionService = Depends(get_ingestion_service),
) -> DatasetDetailResponse:
    """Ingest, validate, store, and profile a dataset."""
    return await service.ingest_dataset(upload_file=file, sheet_name=sheet_name)


@router.get(
    "",
    response_model=DatasetListResponse,
    status_code=status.HTTP_200_OK,
    summary="List Ingested Datasets",
    description="Retrieve metadata for all previously ingested datasets in reverse chronological order.",
)
async def list_datasets(
    service: IngestionService = Depends(get_ingestion_service),
) -> DatasetListResponse:
    """List all dataset catalog entries."""
    return service.list_datasets()


@router.get(
    "/{dataset_id}",
    response_model=DatasetDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Dataset Details and Profile",
    description="Retrieve metadata and statistical profile for a specific dataset ID.",
)
async def get_dataset(
    dataset_id: str,
    service: IngestionService = Depends(get_ingestion_service),
) -> DatasetDetailResponse:
    """Retrieve metadata and profiling report for a single dataset."""
    return service.get_dataset(dataset_id=dataset_id)


@router.delete(
    "/{dataset_id}",
    response_model=DeleteDatasetResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete Dataset",
    description="Delete stored dataset file and its associated metadata/profile.",
)
async def delete_dataset(
    dataset_id: str,
    service: IngestionService = Depends(get_ingestion_service),
) -> DeleteDatasetResponse:
    """Safely delete dataset and metadata records."""
    return service.delete_dataset(dataset_id=dataset_id)
