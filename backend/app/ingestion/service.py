"""Ingestion service coordinating validation, persistence, and profiling."""

import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from fastapi import UploadFile
from app.core.exceptions import DatasetNotFoundException, FileValidationException
from app.core.logging import get_logger
from app.ingestion.metadata_store import LocalMetadataStore, MetadataStore
from app.ingestion.readers import read_csv_dataset, read_excel_dataset
from app.ingestion.storage import LocalFileStorage, StorageBackend
from app.ingestion.validators import (
    sanitize_filename,
    stream_upload_to_temp,
    validate_file_extension,
    validate_xlsx_content,
)
from app.profiling.profiler import profile_dataset
from app.schemas.dataset import (
    DatasetListResponse,
    DatasetMetadata,
    DeleteDatasetResponse,
)
from app.schemas.profiling import DatasetDetailResponse, DatasetProfile

logger = get_logger(__name__)


class IngestionService:
    """Coordinates dataset ingestion, file storage, profiling, and metadata persistence."""

    def __init__(
        self,
        storage: Optional[StorageBackend] = None,
        metadata_store: Optional[MetadataStore] = None,
    ):
        self.storage = storage or LocalFileStorage()
        self.metadata_store = metadata_store or LocalMetadataStore()

    async def ingest_dataset(
        self, upload_file: UploadFile, sheet_name: Optional[str] = None
    ) -> DatasetDetailResponse:
        """Validate, store, and profile an incoming dataset upload."""
        raw_filename = upload_file.filename or ""
        clean_filename = sanitize_filename(raw_filename)
        file_ext = validate_file_extension(clean_filename)
        dataset_id = str(uuid.uuid4())

        # Create temporary working file
        with tempfile.NamedTemporaryFile(suffix=f".{file_ext}", delete=False) as tmp:
            temp_path = Path(tmp.name)

        try:
            # 1. Stream upload to temp and validate size limit
            file_size_bytes = stream_upload_to_temp(upload_file, temp_path)

            # 2. Content integrity validation
            if file_ext == "xlsx":
                validate_xlsx_content(temp_path)

            # 3. Read dataset into DataFrame
            selected_sheet: Optional[str] = None
            if file_ext == "csv":
                df = read_csv_dataset(temp_path)
            elif file_ext == "xlsx":
                df, selected_sheet = read_excel_dataset(temp_path, sheet_name=sheet_name)
            else:
                raise FileValidationException(f"Unsupported format: {file_ext}")

            # 4. Generate metadata
            row_count = len(df)
            col_count = len(df.columns)
            timestamp = datetime.now(timezone.utc).isoformat()

            metadata = DatasetMetadata(
                dataset_id=dataset_id,
                original_filename=clean_filename,
                file_format=file_ext,
                file_size_bytes=file_size_bytes,
                upload_timestamp=timestamp,
                row_count=row_count,
                column_count=col_count,
                selected_sheet=selected_sheet,
            )

            # 5. Run statistical profiling
            profile = profile_dataset(dataset_id=dataset_id, df=df)

            # 6. Persist original file in controlled storage with transactional rollback
            stored_in_storage = False
            try:
                self.storage.save_file(dataset_id=dataset_id, source=temp_path, extension=file_ext)
                stored_in_storage = True

                # 7. Persist metadata and profile
                self.metadata_store.save(metadata=metadata, profile=profile)
            except Exception:
                # Rollback stored physical file if metadata persistence fails
                if stored_in_storage:
                    self.storage.delete_file(dataset_id=dataset_id, extension=file_ext)
                raise

            logger.info("Successfully ingested dataset_id %s (%s)", dataset_id, raw_filename)
            return DatasetDetailResponse(metadata=metadata, profile=profile)

        finally:
            # Ensure temporary file is always cleaned up, even on errors
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except Exception as err:
                    logger.warning("Failed to remove temporary file %s: %s", temp_path, err)

    def list_datasets(self) -> DatasetListResponse:
        """List metadata for all cataloged datasets."""
        datasets = self.metadata_store.list_all()
        return DatasetListResponse(total=len(datasets), datasets=datasets)

    def get_dataset(self, dataset_id: str) -> DatasetDetailResponse:
        """Retrieve metadata and profiling report for a single dataset."""
        metadata = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        profile = self.metadata_store.get_profile(dataset_id)
        if not profile:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        return DatasetDetailResponse(metadata=metadata, profile=profile)

    def delete_dataset(self, dataset_id: str) -> DeleteDatasetResponse:
        """Safely delete dataset from storage and metadata catalog."""
        metadata = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        # Delete physical file
        self.storage.delete_file(dataset_id=dataset_id, extension=metadata.file_format)

        # Delete metadata and profile
        self.metadata_store.delete(dataset_id=dataset_id)

        logger.info("Successfully deleted dataset_id: %s", dataset_id)
        return DeleteDatasetResponse(
            success=True,
            message=f"Dataset '{dataset_id}' and associated profiles were deleted successfully.",
            dataset_id=dataset_id,
        )
