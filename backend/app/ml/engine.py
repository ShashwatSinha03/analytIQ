"""Main Machine Learning Engine coordinating preprocessing, model fitting, and evaluation."""

import time
from typing import Optional, Tuple
import pandas as pd

from app.core.exceptions import DatasetNotFoundException, DatasetProcessingException
from app.core.logging import get_logger
from app.ingestion.metadata_store import LocalMetadataStore, MetadataStore
from app.ingestion.readers import read_csv_dataset, read_excel_dataset
from app.ingestion.storage import LocalFileStorage, StorageBackend
from app.ml.anomaly_detection import AnomalyDetector
from app.ml.clustering import Clusterer
from app.ml.preprocessing import MLPreprocessor
from app.schemas.dataset import DatasetMetadata
from app.schemas.ml import (
    AnomalyDetectionRequest,
    AnomalyDetectionResponse,
    ClusteringRequest,
    ClusteringResponse,
)
from app.schemas.profiling import DatasetProfile

logger = get_logger(__name__)


class MLEngine:
    """Orchestrator for deterministic machine learning operations (Anomaly Detection & Clustering)."""

    def __init__(
        self,
        storage: Optional[StorageBackend] = None,
        metadata_store: Optional[MetadataStore] = None,
    ):
        self.storage = storage or LocalFileStorage()
        self.metadata_store = metadata_store or LocalMetadataStore()

    def _load_dataset(self, dataset_id: str) -> Tuple[pd.DataFrame, DatasetMetadata, DatasetProfile]:
        """Retrieve stored dataset file, metadata record, and statistical profile."""
        metadata = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        profile = self.metadata_store.get_profile(dataset_id)
        if not profile:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        try:
            file_path = self.storage.get_file_path(dataset_id, metadata.file_format)
        except Exception:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        try:
            if metadata.file_format == "csv":
                df = read_csv_dataset(file_path)
            elif metadata.file_format == "xlsx":
                df, _ = read_excel_dataset(file_path, sheet_name=metadata.selected_sheet)
            else:
                raise DatasetProcessingException(f"Unsupported format: {metadata.file_format}")
        except Exception as err:
            logger.error("Failed to read dataset '%s' for ML engine: %s", dataset_id, err)
            raise DatasetProcessingException(f"Failed to load dataset: {str(err)}")

        return df, metadata, profile

    def detect_anomalies(
        self, dataset_id: str, request: AnomalyDetectionRequest
    ) -> AnomalyDetectionResponse:
        """Execute unsupervised anomaly detection (Isolation Forest or Robust Z-Score)."""
        start_time = time.perf_counter()

        df, metadata, profile = self._load_dataset(dataset_id)

        # Preprocess features
        preprocessed = MLPreprocessor.preprocess(
            df=df,
            metadata=metadata,
            profile=profile,
            requested_features=request.features,
            scaling_method=request.scaling,
            missing_value_strategy=request.missing_value_strategy,
        )

        duration_ms = (time.perf_counter() - start_time) * 1000.0

        return AnomalyDetector.detect_anomalies(
            prep=preprocessed,
            dataset_id=dataset_id,
            request=request,
            duration_ms=duration_ms,
        )

    def cluster(
        self, dataset_id: str, request: ClusteringRequest
    ) -> ClusteringResponse:
        """Execute unsupervised clustering (K-Means or DBSCAN) with mathematical evaluation."""
        start_time = time.perf_counter()

        df, metadata, profile = self._load_dataset(dataset_id)

        # Preprocess features
        preprocessed = MLPreprocessor.preprocess(
            df=df,
            metadata=metadata,
            profile=profile,
            requested_features=request.features,
            scaling_method=request.scaling,
            missing_value_strategy=request.missing_value_strategy,
        )

        duration_ms = (time.perf_counter() - start_time) * 1000.0

        return Clusterer.execute_clustering(
            prep=preprocessed,
            dataset_id=dataset_id,
            request=request,
            duration_ms=duration_ms,
        )
