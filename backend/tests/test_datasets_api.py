"""Comprehensive API tests for dataset ingestion, listing, retrieval, and deletion."""

import io
from pathlib import Path
import pandas as pd
import pytest
from fastapi import status
from fastapi.testclient import TestClient
from app.core.config import get_settings


def create_csv_bytes(data: dict) -> io.BytesIO:
    """Helper to create an in-memory CSV file."""
    df = pd.DataFrame(data)
    buffer = io.BytesIO()
    df.to_csv(buffer, index=False)
    buffer.seek(0)
    return buffer


def create_excel_bytes(data_dict: dict, sheet_name: str = "Sheet1") -> io.BytesIO:
    """Helper to create an in-memory Excel (.xlsx) file."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, data in data_dict.items():
            pd.DataFrame(data).to_excel(writer, sheet_name=name, index=False)
    buffer.seek(0)
    return buffer


# ==============================================================================
# Success Scenarios
# ==============================================================================

def test_upload_valid_csv(client: TestClient) -> None:
    """Verify that a valid CSV file is uploaded, stored, and profiled accurately."""
    csv_file = create_csv_bytes({
        "id": [1, 2, 3, 4, 5],
        "name": ["Alice", "Bob", "Charlie", "David", "Eve"],
        "age": [25, 30, 35, 40, 45],
        "score": [88.5, 92.0, 79.5, 85.0, 95.5],
        "signup_date": ["2023-01-15", "2023-02-20", "2023-03-10", "2023-04-05", "2023-05-12"],
    })

    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("users.csv", csv_file, "text/csv")},
    )

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()

    # Verify metadata
    metadata = data["metadata"]
    assert metadata["original_filename"] == "users.csv"
    assert metadata["file_format"] == "csv"
    assert metadata["row_count"] == 5
    assert metadata["column_count"] == 5
    assert "dataset_id" in metadata
    assert metadata["file_size_bytes"] > 0

    # Verify profile
    profile = data["profile"]
    assert profile["dataset_id"] == metadata["dataset_id"]
    assert profile["duplicate_rows_count"] == 0
    assert len(profile["columns"]) == 5

    # Check numeric column profile (age)
    age_col = next(c for c in profile["columns"] if c["name"] == "age")
    assert age_col["inferred_type"] == "numeric"
    assert age_col["null_count"] == 0
    assert age_col["numeric_summary"]["mean"] == 35.0
    assert age_col["numeric_summary"]["min"] == 25.0
    assert age_col["numeric_summary"]["max"] == 45.0

    # Check date candidate column
    date_col = next(c for c in profile["columns"] if c["name"] == "signup_date")
    assert date_col["candidate_datetime"] is True

    # Check identifier candidate column
    id_col = next(c for c in profile["columns"] if c["name"] == "id")
    assert id_col["candidate_identifier"] is True


def test_upload_valid_xlsx(client: TestClient) -> None:
    """Verify that a valid Excel (.xlsx) file is uploaded and profiled."""
    excel_file = create_excel_bytes({
        "SalesData": {
            "order_id": [101, 102, 103],
            "amount": [150.0, 200.5, 300.25],
            "category": ["Electronics", "Furniture", "Electronics"],
        },
        "OtherSheet": {
            "x": [1, 2],
        },
    })

    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("sales.xlsx", excel_file, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["metadata"]["file_format"] == "xlsx"
    assert data["metadata"]["selected_sheet"] == "SalesData"
    assert data["metadata"]["row_count"] == 3
    assert data["metadata"]["column_count"] == 3


def test_upload_xlsx_with_specific_sheet(client: TestClient) -> None:
    """Verify selecting a specific sheet via sheet_name form field."""
    excel_file = create_excel_bytes({
        "SheetA": {"col_a": [1, 2]},
        "SheetB": {"col_b": ["x", "y", "z"]},
    })

    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("multi.xlsx", excel_file, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "SheetB"},
    )

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["metadata"]["selected_sheet"] == "SheetB"
    assert data["metadata"]["row_count"] == 3
    assert data["profile"]["columns"][0]["name"] == "col_b"


def test_upload_csv_with_missing_values_and_duplicates(client: TestClient) -> None:
    """Verify profiling handles missing values and duplicate rows with warnings."""
    csv_file = create_csv_bytes({
        "col1": [1, 2, 2, 4, None],
        "col2": ["A", "B", "B", "D", "E"],
        "empty_col": [None, None, None, None, None],
    })

    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("dirty.csv", csv_file, "text/csv")},
    )

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    profile = data["profile"]

    # Duplicates detection (row 2 and 3 are exact duplicates)
    assert profile["duplicate_rows_count"] == 1

    # Empty column warning
    warnings = profile["warnings"]
    warning_codes = [w["code"] for w in warnings]
    assert "DUPLICATE_ROWS" in warning_codes
    assert "EMPTY_COLUMN" in warning_codes

    # Column level null percentage
    empty_col = next(c for c in profile["columns"] if c["name"] == "empty_col")
    assert empty_col["null_count"] == 5
    assert empty_col["null_percentage"] == 100.0


def test_list_and_get_dataset(client: TestClient) -> None:
    """Verify dataset listing and single retrieval."""
    csv1 = create_csv_bytes({"a": [1, 2]})
    csv2 = create_csv_bytes({"b": [3, 4, 5]})

    res1 = client.post("/api/v1/datasets/upload", files={"file": ("f1.csv", csv1, "text/csv")})
    res2 = client.post("/api/v1/datasets/upload", files={"file": ("f2.csv", csv2, "text/csv")})

    id1 = res1.json()["metadata"]["dataset_id"]
    id2 = res2.json()["metadata"]["dataset_id"]

    # List datasets
    list_res = client.get("/api/v1/datasets")
    assert list_res.status_code == status.HTTP_200_OK
    list_data = list_res.json()
    assert list_data["total"] >= 2
    ids = [d["dataset_id"] for d in list_data["datasets"]]
    assert id1 in ids
    assert id2 in ids

    # Get single dataset
    get_res = client.get(f"/api/v1/datasets/{id1}")
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.json()["metadata"]["dataset_id"] == id1


def test_delete_dataset(client: TestClient) -> None:
    """Verify that deleting a dataset removes it from catalog and returns 404 subsequently."""
    csv_file = create_csv_bytes({"col": [1, 2, 3]})
    upload_res = client.post("/api/v1/datasets/upload", files={"file": ("to_delete.csv", csv_file, "text/csv")})
    dataset_id = upload_res.json()["metadata"]["dataset_id"]

    # Delete dataset
    del_res = client.delete(f"/api/v1/datasets/{dataset_id}")
    assert del_res.status_code == status.HTTP_200_OK
    assert del_res.json()["success"] is True
    assert del_res.json()["dataset_id"] == dataset_id

    # Verify retrieval now 404s
    get_res = client.get(f"/api/v1/datasets/{dataset_id}")
    assert get_res.status_code == status.HTTP_404_NOT_FOUND


# ==============================================================================
# Failure and Validation Scenarios
# ==============================================================================

def test_upload_unsupported_extension(client: TestClient) -> None:
    """Reject files with unsupported file extensions."""
    file_content = io.BytesIO(b"some content")
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("data.json", file_content, "application/json")},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["error"]["code"] == "FILE_VALIDATION_ERROR"
    assert "Only .csv and .xlsx files are supported" in response.json()["error"]["message"]


def test_upload_empty_file(client: TestClient) -> None:
    """Reject empty 0-byte file."""
    empty_file = io.BytesIO(b"")
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("empty.csv", empty_file, "text/csv")},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "empty" in response.json()["error"]["message"].lower()


def test_upload_malformed_csv(client: TestClient) -> None:
    """Reject corrupted/malformed CSV file."""
    malformed = io.BytesIO(b'a,b,c\n1,2\n3,4,5,6,7\n')
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("malformed.csv", malformed, "text/csv")},
    )
    assert response.status_code in {status.HTTP_400_BAD_REQUEST, getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)}


def test_upload_binary_disguised_as_csv(client: TestClient) -> None:
    """Reject binary file disguised as .csv (e.g. contains null bytes)."""
    binary_content = io.BytesIO(b"\x00\x01\x02\x03\x04binarycontent")
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("fake.csv", binary_content, "text/csv")},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "binary data" in response.json()["error"]["message"].lower()


def test_upload_corrupt_xlsx(client: TestClient) -> None:
    """Reject corrupt or invalid Excel (.xlsx) file."""
    corrupt = io.BytesIO(b"Not an actual zip or excel file content")
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("corrupt.xlsx", corrupt, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "excel" in response.json()["error"]["message"].lower()


def test_upload_nonexistent_excel_sheet(client: TestClient) -> None:
    """Reject upload when requested sheet_name does not exist in the workbook."""
    excel_file = create_excel_bytes({"MainSheet": {"a": [1, 2]}})
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("test.xlsx", excel_file, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "NonExistentSheet"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "does not exist" in response.json()["error"]["message"]


def test_get_nonexistent_dataset(client: TestClient) -> None:
    """Return 404 when querying a non-existent dataset ID."""
    response = client.get("/api/v1/datasets/non-existent-uuid-1234")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["error"]["code"] == "DATASET_NOT_FOUND"


def test_delete_nonexistent_dataset(client: TestClient) -> None:
    """Return 404 when attempting to delete a non-existent dataset ID."""
    response = client.delete("/api/v1/datasets/non-existent-uuid-1234")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["error"]["code"] == "DATASET_NOT_FOUND"
