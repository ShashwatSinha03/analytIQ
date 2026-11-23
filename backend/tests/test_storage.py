"""Tests for storage isolation, file preservation, and cleanup reliability."""

import io
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import pytest
from fastapi import status
from fastapi.testclient import TestClient
from app.ingestion.storage import LocalFileStorage


def test_original_file_preserved_byte_exact(client: TestClient, tmp_path: Path) -> None:
    """Verify that stored file matches original uploaded bytes without alteration."""
    raw_csv_content = b"user_id,amount,tag\n101,45.5,promo\n102,99.9,sale\n103,12.0,retail\n"
    csv_file = io.BytesIO(raw_csv_content)

    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("exact_test.csv", csv_file, "text/csv")},
    )

    assert response.status_code == status.HTTP_201_CREATED
    dataset_id = response.json()["metadata"]["dataset_id"]

    # Locate the stored file in the temporary storage dir
    storage_dir = tmp_path / "storage"
    stored_file = storage_dir / f"{dataset_id}.csv"

    assert stored_file.exists()
    assert stored_file.read_bytes() == raw_csv_content


def test_cleanup_on_validation_failure(client: TestClient, tmp_path: Path) -> None:
    """Verify that failed ingestion cleans up any temporary files."""
    malformed_data = io.BytesIO(b"a,b\n1,2\n3,4,5,6\n")

    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("fail_clean.csv", malformed_data, "text/csv")},
    )

    assert response.status_code in {status.HTTP_400_BAD_REQUEST, getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)}

    # Ensure no stored files were created
    storage_dir = tmp_path / "storage"
    stored_files = list(storage_dir.glob("*"))
    assert len(stored_files) == 0


def test_file_size_limit_exceeded(client: TestClient) -> None:
    """Verify 413 error when file exceeds configured MAX_UPLOAD_SIZE_BYTES."""
    large_payload = io.BytesIO(b"x" * 2000)

    with patch("app.ingestion.validators.get_settings") as mock_settings:
        mock_settings.return_value.MAX_UPLOAD_SIZE_BYTES = 500  # 500 bytes limit
        response = client.post(
            "/api/v1/datasets/upload",
            files={"file": ("too_large.csv", large_payload, "text/csv")},
        )

    assert response.status_code == getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413)
    assert response.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_dataset_row_limit_exceeded(client: TestClient) -> None:
    """Verify 422 error when row count exceeds MAX_DATASET_ROWS."""
    rows = [{"id": i, "val": f"val_{i}"} for i in range(50)]
    df = pd.DataFrame(rows)
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    buf.seek(0)

    with patch("app.ingestion.readers.get_settings") as mock_settings:
        mock_settings.return_value.MAX_DATASET_ROWS = 20  # Limit to 20 rows
        response = client.post(
            "/api/v1/datasets/upload",
            files={"file": ("many_rows.csv", buf, "text/csv")},
        )

    assert response.status_code == getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)
    assert response.json()["error"]["code"] == "ROW_LIMIT_EXCEEDED"
    assert "exceeds maximum limit" in response.json()["error"]["message"]


def test_path_traversal_rejection(tmp_path: Path) -> None:
    """Verify LocalFileStorage rejects path traversal inputs."""
    storage = LocalFileStorage(base_dir=tmp_path / "safe")

    with pytest.raises(ValueError, match="Path traversal"):
        storage.save_file("../../etc/passwd", io.BytesIO(b"test"), "csv")
