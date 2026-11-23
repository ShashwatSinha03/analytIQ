"""Dataset loading and in-memory DuckDB session management."""

from contextlib import contextmanager
from typing import Generator, Optional
import duckdb
from app.core.config import get_settings
from app.core.exceptions import DatasetNotFoundException, DatasetProcessingException
from app.core.logging import get_logger
from app.ingestion.metadata_store import MetadataStore
from app.ingestion.readers import read_csv_dataset, read_excel_dataset
from app.ingestion.storage import StorageBackend

logger = get_logger(__name__)


class DatasetLoader:
    """Manages loading physical dataset files into isolated in-memory DuckDB sessions."""

    def __init__(self, storage: StorageBackend, metadata_store: MetadataStore):
        self.storage = storage
        self.metadata_store = metadata_store

    @contextmanager
    def load_duckdb_session(self, dataset_id: str) -> Generator[duckdb.DuckDBPyConnection, None, None]:
        """Create an ephemeral, locked-down DuckDB in-memory session registered with dataset data."""
        # 1. Verify dataset exists in metadata
        metadata = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        # 2. Retrieve physical file path
        try:
            file_path = self.storage.get_file_path(dataset_id, metadata.file_format)
        except Exception as err:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        # 3. Read dataset into Pandas DataFrame safely
        try:
            if metadata.file_format == "csv":
                df = read_csv_dataset(file_path)
            elif metadata.file_format == "xlsx":
                df, _ = read_excel_dataset(file_path, sheet_name=metadata.selected_sheet)
            else:
                raise DatasetProcessingException(f"Unsupported format: {metadata.file_format}")
        except Exception as err:
            logger.error("Failed to read dataset '%s' for analytical engine: %s", dataset_id, err)
            raise DatasetProcessingException(f"Failed to load dataset: {str(err)}")

        # 4. Open in-memory DuckDB connection with strict external access disabled
        settings = get_settings()
        connection = duckdb.connect(
            database=":memory:",
            config={
                "enable_external_access": False,
                "threads": settings.DUCKDB_THREADS,
            },
        )

        try:
            # Register in-memory table
            connection.register("dataset_table", df)
            yield connection
        finally:
            try:
                connection.close()
            except Exception:
                pass
