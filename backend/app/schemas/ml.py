"""Pydantic schemas and contracts for the machine learning engine."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AnomalyAlgorithm(str, Enum):
    """Supported anomaly detection algorithms."""
    ISOLATION_FOREST = "isolation_forest"
    ROBUST_ZSCORE = "robust_zscore"


class ClusteringAlgorithm(str, Enum):
    """Supported unsupervised clustering algorithms."""
    KMEANS = "kmeans"
    DBSCAN = "dbscan"


class ScalingMethod(str, Enum):
    """Feature scaling techniques."""
    STANDARD = "standard"
    ROBUST = "robust"
    MINMAX = "minmax"
    NONE = "none"


class MissingValueStrategy(str, Enum):
    """Strategies for handling missing values in ML features."""
    DROP = "drop"
    MEDIAN_IMPUTE = "median_impute"
    MEAN_IMPUTE = "mean_impute"


# ==============================================================================
# Request Schemas
# ==============================================================================

class AnomalyDetectionRequest(BaseModel):
    """Request payload for anomaly detection."""
    algorithm: AnomalyAlgorithm = Field(
        default=AnomalyAlgorithm.ISOLATION_FOREST,
        description="Algorithm to use: isolation_forest or robust_zscore",
    )
    features: Optional[List[str]] = Field(
        default=None,
        description="Explicit feature columns. If omitted, all compatible numeric and low-cardinality columns are selected.",
    )
    contamination: Optional[float] = Field(
        default=0.05,
        ge=0.001,
        le=0.5,
        description="Expected proportion of anomalies in the dataset (for isolation_forest)",
    )
    n_estimators: Optional[int] = Field(
        default=100,
        ge=10,
        le=500,
        description="Number of isolation trees in the forest",
    )
    random_state: Optional[int] = Field(
        default=42,
        description="Random seed for deterministic, reproducible results",
    )
    z_score_threshold: Optional[float] = Field(
        default=3.0,
        ge=1.0,
        le=10.0,
        description="Modified Z-score / MAD threshold for flagging an observation (for robust_zscore)",
    )
    scaling: ScalingMethod = Field(
        default=ScalingMethod.ROBUST,
        description="Feature scaling method prior to model fitting",
    )
    missing_value_strategy: MissingValueStrategy = Field(
        default=MissingValueStrategy.MEDIAN_IMPUTE,
        description="Handling strategy for null or NaN values",
    )
    limit: Optional[int] = Field(
        default=100,
        ge=1,
        le=1000,
        description="Maximum number of anomalous records returned in the response",
    )


class ClusteringRequest(BaseModel):
    """Request payload for unsupervised clustering."""
    algorithm: ClusteringAlgorithm = Field(
        default=ClusteringAlgorithm.KMEANS,
        description="Clustering algorithm: kmeans or dbscan",
    )
    features: Optional[List[str]] = Field(
        default=None,
        description="Explicit feature columns. If omitted, compatible numeric columns are selected.",
    )
    n_clusters: Optional[int] = Field(
        default=3,
        ge=2,
        le=20,
        description="Number of clusters to form (for kmeans)",
    )
    eps: Optional[float] = Field(
        default=0.5,
        ge=0.01,
        le=100.0,
        description="Maximum neighborhood distance between two samples (for dbscan)",
    )
    min_samples: Optional[int] = Field(
        default=5,
        ge=2,
        le=100,
        description="Minimum number of samples in a neighborhood for core point status (for dbscan)",
    )
    random_state: Optional[int] = Field(
        default=42,
        description="Random seed for deterministic initialization (for kmeans)",
    )
    scaling: ScalingMethod = Field(
        default=ScalingMethod.STANDARD,
        description="Feature scaling method prior to distance computation",
    )
    missing_value_strategy: MissingValueStrategy = Field(
        default=MissingValueStrategy.MEDIAN_IMPUTE,
        description="Handling strategy for null or NaN values",
    )
    compute_evaluation: bool = Field(
        default=True,
        description="Whether to compute silhouette, Davies-Bouldin, and Calinski-Harabasz metrics",
    )
    limit: Optional[int] = Field(
        default=100,
        ge=1,
        le=1000,
        description="Maximum sample observations with cluster assignments returned in response",
    )


# ==============================================================================
# Response Schemas
# ==============================================================================

class PreprocessingSummary(BaseModel):
    """Detailed summary of data preparation actions and feature engineering."""
    initial_rows: int = Field(..., description="Total rows in source dataset")
    processed_rows: int = Field(..., description="Rows retained after missing value handling")
    dropped_rows: int = Field(0, description="Rows dropped due to missing values or invalid data")
    selected_features: List[str] = Field(default_factory=list, description="Original columns selected for ML")
    dropped_features: List[str] = Field(default_factory=list, description="Columns excluded (identifiers, constant, high cardinality)")
    encoded_feature_names: List[str] = Field(default_factory=list, description="Final feature names fed to ML model")
    encoded_dimension: int = Field(..., description="Number of numeric dimensions after encoding")
    scaling_applied: str = Field(..., description="Scaling transformation performed")
    missing_value_handling: str = Field(..., description="Missing value strategy applied")
    notes: List[str] = Field(default_factory=list, description="Diagnostic notes about preprocessing choices")


class AnomalyRecord(BaseModel):
    """An individual flagged anomalous observation with evidence and feature indicators."""
    row_index: int = Field(..., description="Original zero-based row index in source dataset")
    is_anomaly: bool = Field(True, description="Whether observation was classified as anomalous")
    anomaly_score: float = Field(..., description="Normalized anomaly score (higher indicates more atypical)")
    original_features: Dict[str, Any] = Field(default_factory=dict, description="Raw feature values for this observation")
    contributing_features: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Features exhibiting highest statistical deviation, provided as supporting indicators (not causal attribution)",
    )
    explanation: str = Field(..., description="Descriptive summary of why observation is statistically unusual")


class AnomalyDetectionResponse(BaseModel):
    """Comprehensive anomaly detection results and execution metadata."""
    dataset_id: str = Field(..., description="Analyzed dataset identifier")
    algorithm: str = Field(..., description="Anomaly algorithm used")
    total_rows_analyzed: int = Field(..., description="Total rows processed through model")
    anomalies_detected: int = Field(..., description="Number of anomalous observations identified")
    anomaly_percentage: float = Field(..., description="Percentage of analyzed dataset flagged as anomalous")
    preprocessing_summary: PreprocessingSummary = Field(..., description="Data preparation provenance")
    anomalies: List[AnomalyRecord] = Field(default_factory=list, description="Flagged anomalous records")
    execution_duration_ms: float = Field(..., description="Model fitting and prediction duration in milliseconds")
    warnings: List[str] = Field(default_factory=list, description="Warnings or domain caveats")


class ClusterSummary(BaseModel):
    """Profile of a single discovered cluster."""
    cluster_id: int = Field(..., description="Cluster identifier (-1 denotes DBSCAN noise points)")
    is_noise: bool = Field(False, description="Whether this group represents unclustered noise points")
    observation_count: int = Field(..., description="Number of observations assigned to this cluster")
    percentage: float = Field(..., description="Proportion of analyzed dataset in this cluster")
    feature_means: Dict[str, float] = Field(default_factory=dict, description="Mean values for numeric features")
    feature_medians: Dict[str, float] = Field(default_factory=dict, description="Median values for numeric features")
    categorical_modes: Optional[Dict[str, Any]] = Field(None, description="Dominant categories in this cluster")
    distinguishing_features: List[str] = Field(default_factory=list, description="Features that distinguish this cluster from global average")


class ClusteringEvaluationMetrics(BaseModel):
    """Mathematical evaluation scores for cluster quality and separation."""
    silhouette_score: Optional[float] = Field(None, description="Mean Silhouette Coefficient (-1 to 1; higher is better separated)")
    davies_bouldin_index: Optional[float] = Field(None, description="Davies-Bouldin index (lower indicates better clustering)")
    calinski_harabasz_score: Optional[float] = Field(None, description="Variance Ratio / Calinski-Harabasz score (higher indicates denser, better separated clusters)")
    sample_size_evaluated: int = Field(..., description="Number of samples evaluated (subsampled if dataset is large)")
    metrics_available: bool = Field(..., description="Whether metrics could be computed mathematically")
    explanation: Dict[str, str] = Field(default_factory=dict, description="Explanations of each metric")
    warnings: List[str] = Field(default_factory=list, description="Evaluation limitations or edge case notes")


class ClusterAssignmentRecord(BaseModel):
    """Cluster assignment for a specific sample observation."""
    row_index: int = Field(..., description="Original zero-based row index in source dataset")
    cluster_id: int = Field(..., description="Assigned cluster identifier (-1 for noise)")
    is_noise: bool = Field(False, description="True if marked as noise by DBSCAN")
    original_features: Dict[str, Any] = Field(default_factory=dict, description="Raw feature values")


class ClusteringResponse(BaseModel):
    """Comprehensive clustering results, cluster profiles, and evaluation metrics."""
    dataset_id: str = Field(..., description="Analyzed dataset identifier")
    algorithm: str = Field(..., description="Clustering algorithm used")
    total_rows_analyzed: int = Field(..., description="Total observations clustered")
    cluster_count: int = Field(..., description="Number of distinct clusters discovered (excluding noise)")
    noise_count: int = Field(0, description="Number of noise observations identified (for DBSCAN)")
    noise_percentage: float = Field(0.0, description="Percentage of observations classified as noise")
    clusters: List[ClusterSummary] = Field(default_factory=list, description="Per-cluster summaries and profiles")
    cluster_centers: Optional[Dict[str, Dict[str, float]]] = Field(
        None, description="Cluster centroids mapped back to original feature scale (for K-Means)"
    )
    evaluation: Optional[ClusteringEvaluationMetrics] = Field(None, description="Mathematical evaluation metrics")
    sample_assignments: List[ClusterAssignmentRecord] = Field(default_factory=list, description="Sample of row-level cluster assignments")
    preprocessing_summary: PreprocessingSummary = Field(..., description="Data preparation provenance")
    execution_duration_ms: float = Field(..., description="Clustering execution duration in milliseconds")
    warnings: List[str] = Field(default_factory=list, description="Methodological notes and caveats")
