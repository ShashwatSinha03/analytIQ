"""Tests for application health and status endpoints."""

from fastapi import status
from fastapi.testclient import TestClient


def test_health_check_success(client: TestClient) -> None:
    """Verify that GET /api/v1/health returns 200 and expected schema."""
    response = client.get("/api/v1/health")
    assert response.status_code == status.HTTP_200_OK

    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "environment" in data
    assert "timestamp" in data
    assert "services" in data
    assert data["services"].get("api") == "operational"

    # Ensure no secrets or sensitive internal configuration leaked
    forbidden_keys = {"secret", "key", "password", "token", "database_url"}
    response_text = response.text.lower()
    for key in forbidden_keys:
        assert key not in response_text


def test_not_found_returns_structured_error(client: TestClient) -> None:
    """Verify that requesting a non-existent route returns standard JSON error."""
    response = client.get("/api/v1/non-existent-endpoint")
    assert response.status_code == status.HTTP_404_NOT_FOUND

    data = response.json()
    assert data["success"] is False
    assert "error" in data
    assert data["error"]["code"] == "HTTP_404"
    assert data["error"]["path"] == "/api/v1/non-existent-endpoint"
