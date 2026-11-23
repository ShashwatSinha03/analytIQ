"""Targeted regression and safety audit tests covering edge cases and resource security."""

import io
import zipfile
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import pytest
from fastapi import status
from fastapi.testclient import TestClient
from app.ingestion.metadata_store import LocalMetadataStore
from app.ingestion.service import IngestionService
from app.ingestion.storage import LocalFileStorage
from app.profiling.numeric import calculate_numeric_summary
from app.profiling.profiler import profile_dataset


# ==============================================================================
# 1. Memory and Resource Safety Tests
# ==============================================================================

def test_header_only_csv_rejected(client: TestClient) -> None:
    """Verify that a CSV with headers but zero data rows is rejected as empty."""
    header_only = io.BytesIO(b"id,name,amount\n")
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("header_only.csv", header_only, "text/csv")},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "no data rows" in response.json()["error"]["message"].lower()


def test_zip_bomb_xlsx_rejected(client: TestClient) -> None:
    """Verify that an Excel archive with excessive uncompressed content is rejected."""
    # Create a synthetic zip bomb: small compressed data expanding to excessive uncompressed size
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 10MB of zeros compresses down to a few kilobytes
        zf.writestr("[Content_Types].xml", b"0" * (10 * 1024 * 1024))
        zf.writestr("xl/workbook.xml", b"0" * (10 * 1024 * 1024))

    buf.seek(0)

    # Patch MAX_UPLOAD_SIZE_BYTES to a small value so 20MB exceeds the safety threshold
    with patch("app.ingestion.validators.get_settings") as mock_settings:
        mock_settings.return_value.MAX_UPLOAD_SIZE_BYTES = 2 * 1024 * 1024  # 2MB max -> 10MB safety threshold
        response = client.post(
            "/api/v1/datasets/upload",
            files={"file": ("bomb.xlsx", buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "safety threshold" in response.json()["error"]["message"].lower() or "zip bomb" in response.json()["error"]["message"].lower()


def test_transactional_storage_rollback_on_metadata_failure(client: TestClient, tmp_path: Path) -> None:
    """Verify that if metadata persistence fails, the file in storage is rolled back."""
    storage_dir = tmp_path / "storage"
    metadata_dir = tmp_path / "metadata"
    storage_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    storage = LocalFileStorage(base_dir=storage_dir)
    metadata_store = LocalMetadataStore(base_dir=metadata_dir)
    service = IngestionService(storage=storage, metadata_store=metadata_store)

    csv_data = io.BytesIO(b"col_a,col_b\n1,2\n3,4\n")

    with patch.object(metadata_store, "save", side_effect=IOError("Simulated disk write failure")):
        with pytest.raises(IOError, match="Simulated disk write failure"):
            import asyncio
            from fastapi import UploadFile
            upload_file = UploadFile(filename="rollback_test.csv", file=csv_data)
            asyncio.run(service.ingest_dataset(upload_file=upload_file))

    # Verify no orphaned files remain in storage directory
    stored_files = list(storage_dir.glob("*"))
    assert len(stored_files) == 0


# ==============================================================================
# 2. Statistical Correctness Tests
# ==============================================================================

def test_single_row_dataset_statistics() -> None:
    """Verify statistical correctness for single-row datasets."""
    df = pd.DataFrame({"score": [85.0], "user_id": ["u_101"], "city": ["Metropolis"]})
    profile = profile_dataset("single_row", df)

    score_col = next(c for c in profile.columns if c.name == "score")
    assert score_col.numeric_summary is not None
    assert score_col.numeric_summary.mean == 85.0
    assert score_col.numeric_summary.median == 85.0
    assert score_col.numeric_summary.min == 85.0
    assert score_col.numeric_summary.max == 85.0
    assert score_col.numeric_summary.q25 == 85.0
    assert score_col.numeric_summary.q75 == 85.0
    # Sample standard deviation (ddof=1) is mathematically undefined (None) for N=1
    assert score_col.numeric_summary.std is None

    # ID detection on single-row: user_id has keyword -> candidate; city has no keyword -> NOT candidate
    user_id_col = next(c for c in profile.columns if c.name == "user_id")
    city_col = next(c for c in profile.columns if c.name == "city")
    assert user_id_col.candidate_identifier is True
    assert city_col.candidate_identifier is False


def test_constant_value_column_statistics() -> None:
    """Verify standard deviation and warnings for constant columns across multiple rows."""
    df = pd.DataFrame({"constant_num": [42.0, 42.0, 42.0, 42.0]})
    profile = profile_dataset("constant_test", df)

    col = profile.columns[0]
    assert col.numeric_summary is not None
    assert col.numeric_summary.mean == 42.0
    assert col.numeric_summary.median == 42.0
    assert col.numeric_summary.min == 42.0
    assert col.numeric_summary.max == 42.0
    # Standard deviation for multiple identical values with ddof=1 is exactly 0.0
    assert col.numeric_summary.std == 0.0

    # Ensure CONSTANT_COLUMN warning is generated
    warning_codes = [w.code for w in profile.warnings]
    assert "CONSTANT_COLUMN" in warning_codes


def test_mixed_numeric_and_string_warning() -> None:
    """Verify that columns with mixed numbers and strings trigger INCONSISTENT_TYPES warning."""
    df = pd.DataFrame({"mixed_col": ["10", "20", "invalid", "40", "50"]})
    profile = profile_dataset("mixed_test", df)

    warning = next((w for w in profile.warnings if w.code == "INCONSISTENT_TYPES"), None)
    assert warning is not None
    assert warning.column == "mixed_col"
    assert "80.0% numeric-like values" in warning.message


def test_suspicious_dates_warning() -> None:
    """Verify that dates with out-of-range years trigger SUSPICIOUS_DATES warning."""
    df = pd.DataFrame({"event_date": ["2023-01-01", "2023-01-02", "1805-06-12", "2023-01-04"]})
    profile = profile_dataset("suspicious_dates", df)

    warning = next((w for w in profile.warnings if w.code == "SUSPICIOUS_DATES"), None)
    assert warning is not None
    assert warning.column == "event_date"
    assert "1805" in warning.message


# ==============================================================================
# 3. Persistence and Recovery Tests
# ==============================================================================

def test_persistence_survives_restart_simulation(tmp_path: Path) -> None:
    """Verify that metadata and stored files reload accurately in a new service instance."""
    storage_dir = tmp_path / "storage"
    metadata_dir = tmp_path / "metadata"
    storage_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    # First session: upload dataset
    service1 = IngestionService(
        storage=LocalFileStorage(base_dir=storage_dir),
        metadata_store=LocalMetadataStore(base_dir=metadata_dir),
    )

    import asyncio
    from fastapi import UploadFile
    csv_file = io.BytesIO(b"item,price\nwidget,19.99\ngadget,29.99\n")
    upload_file = UploadFile(filename="catalog.csv", file=csv_file)
    result = asyncio.run(service1.ingest_dataset(upload_file=upload_file))
    dataset_id = result.metadata.dataset_id

    # Second session: simulate application restart with completely new instances
    service2 = IngestionService(
        storage=LocalFileStorage(base_dir=storage_dir),
        metadata_store=LocalMetadataStore(base_dir=metadata_dir),
    )

    # Verify dataset exists in fresh instance
    loaded_dataset = service2.get_dataset(dataset_id=dataset_id)
    assert loaded_dataset.metadata.dataset_id == dataset_id
    assert loaded_dataset.metadata.original_filename == "catalog.csv"
    assert loaded_dataset.metadata.row_count == 2
    assert loaded_dataset.profile.columns[0].name == "item"
    assert loaded_dataset.profile.columns[1].name == "price"

    # Verify listing works
    all_datasets = service2.list_datasets()
    assert all_datasets.total == 1
    assert all_datasets.datasets[0].dataset_id == dataset_id


def test_repeated_deletion_idempotency(client: TestClient) -> None:
    """Verify that deleting a dataset twice returns 200 on first call and 404 on second call."""
    csv_file = io.BytesIO(b"x,y\n1,2\n")
    res = client.post("/api/v1/datasets/upload", files={"file": ("repeat_del.csv", csv_file, "text/csv")})
    dataset_id = res.json()["metadata"]["dataset_id"]

    # First deletion
    del1 = client.delete(f"/api/v1/datasets/{dataset_id}")
    assert del1.status_code == status.HTTP_200_OK
    assert del1.json()["success"] is True

    # Second deletion
    del2 = client.delete(f"/api/v1/datasets/{dataset_id}")
    assert del2.status_code == status.HTTP_404_NOT_FOUND
    assert del2.json()["error"]["code"] == "DATASET_NOT_FOUND"


def test_path_traversal_returns_not_found(client: TestClient) -> None:
    """Verify that path traversal attempts in dataset ID return 404 rather than unhandled 500."""
    response = client.get("/api/v1/datasets/..%2F..%2Fetc%2Fpasswd")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["success"] is False
