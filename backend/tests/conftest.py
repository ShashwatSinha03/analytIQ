"""Pytest fixtures and configuration for backend testing."""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Generator
import pytest
from fastapi.testclient import TestClient
from app.analytics.engine import AnalyticsEngine
from app.api.v1.endpoints.analytics import get_analytics_engine
from app.api.v1.endpoints.datasets import get_ingestion_service
from app.api.v1.endpoints.ml import get_ml_engine
from app.api.v1.endpoints.planning import get_investigation_planner
from app.ingestion.metadata_store import LocalMetadataStore
from app.ingestion.service import IngestionService
from app.ingestion.storage import LocalFileStorage
from app.main import app
from app.ml.engine import MLEngine
from app.planning.planner import InvestigationPlanner


@pytest.fixture
def isolated_service(tmp_path: Path) -> Generator[IngestionService, None, None]:
    """Provide IngestionService, AnalyticsEngine, MLEngine, and InvestigationPlanner instances using isolated temporary directories."""
    storage_dir = tmp_path / "storage"
    metadata_dir = tmp_path / "metadata"
    storage_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    storage = LocalFileStorage(base_dir=storage_dir)
    metadata_store = LocalMetadataStore(base_dir=metadata_dir)
    service = IngestionService(storage=storage, metadata_store=metadata_store)
    analytics_engine = AnalyticsEngine(storage=storage, metadata_store=metadata_store)
    ml_engine = MLEngine(storage=storage, metadata_store=metadata_store)
    planner = InvestigationPlanner(metadata_store=metadata_store)

    # Override dependencies for FastAPI app
    app.dependency_overrides[get_ingestion_service] = lambda: service
    app.dependency_overrides[get_analytics_engine] = lambda: analytics_engine
    app.dependency_overrides[get_ml_engine] = lambda: ml_engine
    app.dependency_overrides[get_investigation_planner] = lambda: planner
    yield service
    app.dependency_overrides.clear()


@pytest.fixture
def client(isolated_service: IngestionService) -> Generator[TestClient, None, None]:
    """Create a TestClient with isolated ingestion storage for each test."""
    with TestClient(app) as test_client:
        yield test_client
