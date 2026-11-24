"""Evaluation metrics for unsupervised clustering (Silhouette, Davies-Bouldin, Calinski-Harabasz)."""

import math
from typing import Dict, List, Optional, Tuple
import numpy as np
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score

from app.core.config import get_settings
from app.schemas.ml import ClusteringEvaluationMetrics


METRIC_EXPLANATIONS: Dict[str, str] = {
    "silhouette_score": (
        "Measures how similar an observation is to its own cluster compared to other clusters "
        "(-1 to +1; higher values indicate well-separated, cohesive clusters)."
    ),
    "davies_bouldin_index": (
        "Evaluates the ratio of within-cluster distance to between-cluster distance "
        "(lower values indicate better clustering compactness and separation)."
    ),
    "calinski_harabasz_score": (
        "Variance ratio criterion measuring between-cluster dispersion relative to within-cluster dispersion "
        "(higher values indicate denser, better-separated clusters)."
    ),
}


def evaluate_clusters(
    X: np.ndarray,
    labels: np.ndarray,
) -> ClusteringEvaluationMetrics:
    """Calculate mathematical evaluation metrics on clustering results with edge-case handling."""
    settings = get_settings()
    warnings: List[str] = [
        "Clustering metrics measure geometric compactness and separation. "
        "High scores indicate mathematical cluster structure but do not guarantee real-world business significance."
    ]

    n_samples = len(X)

    # 1. Check DBSCAN noise points (-1)
    valid_mask = labels != -1
    valid_X = X[valid_mask]
    valid_labels = labels[valid_mask]

    n_valid = len(valid_X)
    unique_clusters = np.unique(valid_labels)
    n_clusters = len(unique_clusters)

    # Mathematical prerequisites check
    if n_clusters < 2:
        reason = (
            "All observations were classified as noise (-1)."
            if n_valid == 0
            else f"Only {n_clusters} distinct valid cluster exists (minimum 2 clusters required)."
        )
        return ClusteringEvaluationMetrics(
            silhouette_score=None,
            davies_bouldin_index=None,
            calinski_harabasz_score=None,
            sample_size_evaluated=n_valid,
            metrics_available=False,
            explanation=METRIC_EXPLANATIONS,
            warnings=[reason] + warnings,
        )

    if n_valid < 3 or n_clusters >= n_valid:
        return ClusteringEvaluationMetrics(
            silhouette_score=None,
            davies_bouldin_index=None,
            calinski_harabasz_score=None,
            sample_size_evaluated=n_valid,
            metrics_available=False,
            explanation=METRIC_EXPLANATIONS,
            warnings=[f"Insufficient observations ({n_valid}) for {n_clusters} clusters to compute valid metrics."] + warnings,
        )

    # 2. Subsample for expensive metric computation if dataset is large
    sample_size = n_valid
    eval_X = valid_X
    eval_labels = valid_labels

    if n_valid > settings.ML_EVALUATION_MAX_SAMPLES:
        rng = np.random.RandomState(42)
        sample_indices = rng.choice(n_valid, size=settings.ML_EVALUATION_MAX_SAMPLES, replace=False)
        eval_X = valid_X[sample_indices]
        eval_labels = valid_labels[sample_indices]
        sample_size = len(eval_X)
        warnings.append(
            f"Evaluation metrics computed on a deterministic representative sample of {sample_size:,} observations "
            f"(dataset contains {n_valid:,} clustered rows)."
        )

    # Ensure subsample still has at least 2 clusters
    if len(np.unique(eval_labels)) < 2:
        eval_X = valid_X
        eval_labels = valid_labels
        sample_size = n_valid

    # 3. Compute Metrics
    sil_score: Optional[float] = None
    db_score: Optional[float] = None
    ch_score: Optional[float] = None

    try:
        s = float(silhouette_score(eval_X, eval_labels))
        if not (math.isnan(s) or math.isinf(s)):
            sil_score = round(s, 4)
    except Exception as err:
        warnings.append(f"Silhouette score computation omitted: {str(err)}")

    try:
        db = float(davies_bouldin_score(eval_X, eval_labels))
        if not (math.isnan(db) or math.isinf(db)):
            db_score = round(db, 4)
    except Exception as err:
        warnings.append(f"Davies-Bouldin score computation omitted: {str(err)}")

    try:
        ch = float(calinski_harabasz_score(eval_X, eval_labels))
        if not (math.isnan(ch) or math.isinf(ch)):
            ch_score = round(ch, 4)
    except Exception as err:
        warnings.append(f"Calinski-Harabasz score computation omitted: {str(err)}")

    metrics_available = any(m is not None for m in [sil_score, db_score, ch_score])

    return ClusteringEvaluationMetrics(
        silhouette_score=sil_score,
        davies_bouldin_index=db_score,
        calinski_harabasz_score=ch_score,
        sample_size_evaluated=sample_size,
        metrics_available=metrics_available,
        explanation=METRIC_EXPLANATIONS,
        warnings=warnings,
    )
