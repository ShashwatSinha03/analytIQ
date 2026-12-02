"""Unsupervised clustering algorithms (K-Means and DBSCAN) and cluster profile interpretation."""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, KMeans

from app.core.config import get_settings
from app.core.exceptions import MLValidationException, MLExecutionException
from app.ml.evaluation import evaluate_clusters
from app.ml.preprocessing import PreprocessedData
from app.schemas.ml import (
    ClusterAssignmentRecord,
    ClusteringAlgorithm,
    ClusteringRequest,
    ClusteringResponse,
    ClusterSummary,
)


class Clusterer:
    """Executes validated K-Means and DBSCAN clustering and generates cluster profiles."""

    @classmethod
    def execute_clustering(
        cls,
        prep: PreprocessedData,
        dataset_id: str,
        request: ClusteringRequest,
        duration_ms: float,
    ) -> ClusteringResponse:
        """Run clustering algorithm, calculate evaluation metrics, and generate cluster summaries."""
        settings = get_settings()
        warnings = list(prep.warnings)
        n_samples = len(prep.X)

        cluster_centers_dict: Optional[Dict[str, Dict[str, float]]] = None

        try:
            if request.algorithm == ClusteringAlgorithm.KMEANS:
                # 1. K-Means
                k = request.n_clusters if request.n_clusters is not None else 3
                random_state = request.random_state if request.random_state is not None else 42

                if k > settings.ML_MAX_CLUSTERS:
                    raise MLValidationException(
                        f"Requested cluster count {k} exceeds maximum allowed of {settings.ML_MAX_CLUSTERS}."
                    )
                if k >= n_samples:
                    raise MLValidationException(
                        f"Cluster count {k} must be strictly less than the number of observations ({n_samples})."
                    )

                # Early-exit unique observation count check (only need >= k distinct points)
                seen_points = set()
                for row in prep.X:
                    seen_points.add(tuple(row.tolist()))
                    if len(seen_points) >= k:
                        break
                unique_points = len(seen_points)
                if k > unique_points:
                    raise MLValidationException(
                        f"Requested cluster count {k} exceeds the number of distinct observations in the dataset ({unique_points})."
                    )

                kmeans = KMeans(
                    n_clusters=k,
                    random_state=random_state,
                    n_init=3 if n_samples > 10_000 else 10,
                )
                labels = kmeans.fit_predict(prep.X)

                # Inverse transform cluster centers back to unscaled feature space where available
                if prep.scaler is not None and hasattr(prep.scaler, "inverse_transform"):
                    try:
                        raw_centers = prep.scaler.inverse_transform(kmeans.cluster_centers_)
                    except Exception:
                        raw_centers = kmeans.cluster_centers_
                else:
                    raw_centers = kmeans.cluster_centers_

                cluster_centers_dict = {}
                for c_idx in range(k):
                    center_map = {}
                    for f_idx, feat_name in enumerate(prep.feature_names):
                        center_map[feat_name] = round(float(raw_centers[c_idx][f_idx]), 4)
                    cluster_centers_dict[f"cluster_{c_idx}"] = center_map

            elif request.algorithm == ClusteringAlgorithm.DBSCAN:
                # 2. DBSCAN
                eps = request.eps if request.eps is not None else 0.5
                min_samples = request.min_samples if request.min_samples is not None else 5

                warnings.append(
                    "DBSCAN results are highly sensitive to distance scaling, eps, and min_samples. "
                    "Unclustered observations are labeled as noise (cluster -1) and should not be treated as a coherent group."
                )

                dbscan = DBSCAN(eps=eps, min_samples=min_samples, n_jobs=1)
                labels = dbscan.fit_predict(prep.X)

            else:
                raise MLValidationException(f"Unsupported clustering algorithm: {request.algorithm}")

        except (MLValidationException, MLExecutionException):
            raise
        except Exception as err:
            raise MLExecutionException(f"Clustering execution error: {str(err)}")

        # 3. Calculate Cluster Summaries & Profile Interpretation
        unique_labels = np.unique(labels)
        cluster_summaries: List[ClusterSummary] = []
        noise_count = int(np.sum(labels == -1))
        noise_pct = round((noise_count / n_samples) * 100.0, 2)
        valid_cluster_count = int(len([lbl for lbl in unique_labels if lbl != -1]))

        # Global feature statistics for comparison
        orig_numeric = prep.original_df[prep.numeric_feature_names] if prep.numeric_feature_names else pd.DataFrame()
        global_means = orig_numeric.mean().to_dict() if not orig_numeric.empty else {}
        global_stds = orig_numeric.std().to_dict() if not orig_numeric.empty else {}

        for lbl in sorted(unique_labels):
            mask = labels == lbl
            count = int(np.sum(mask))
            pct = round((count / n_samples) * 100.0, 2)
            is_noise = (lbl == -1)

            cluster_numeric_df = orig_numeric.iloc[mask] if not orig_numeric.empty else pd.DataFrame()
            feature_means: Dict[str, float] = {}
            feature_medians: Dict[str, float] = {}
            distinguishing: List[str] = []

            for num_col in prep.numeric_feature_names:
                vals = cluster_numeric_df[num_col].dropna().values.astype(float)
                if len(vals) > 0:
                    c_mean = float(np.mean(vals))
                    c_med = float(np.median(vals))
                    feature_means[num_col] = round(c_mean, 4)
                    feature_medians[num_col] = round(c_med, 4)

                    # Check if distinguishing from global average
                    g_mean = global_means.get(num_col, 0.0)
                    g_std = global_stds.get(num_col, 1.0)
                    if g_std > 1e-9 and not is_noise:
                        z_diff = (c_mean - g_mean) / g_std
                        if abs(z_diff) >= 0.5:
                            direction = "higher" if z_diff > 0 else "lower"
                            distinguishing.append(
                                f"{num_col} is {direction} than average (mean {c_mean:.2f} vs global {g_mean:.2f})"
                            )

            cluster_summaries.append(
                ClusterSummary(
                    cluster_id=int(lbl),
                    is_noise=is_noise,
                    observation_count=count,
                    percentage=pct,
                    feature_means=feature_means,
                    feature_medians=feature_medians,
                    categorical_modes=None,
                    distinguishing_features=distinguishing,
                )
            )

        # 4. Evaluation Metrics
        eval_metrics = None
        if request.compute_evaluation:
            eval_metrics = evaluate_clusters(X=prep.X, labels=labels)

        # 5. Sample Row Assignments
        limit = request.limit if request.limit is not None else 100
        sample_assignments: List[ClusterAssignmentRecord] = []
        for idx in range(min(n_samples, limit)):
            orig_idx = prep.original_indices[idx]
            lbl = int(labels[idx])
            sample_assignments.append(
                ClusterAssignmentRecord(
                    row_index=orig_idx,
                    cluster_id=lbl,
                    is_noise=(lbl == -1),
                    original_features=prep.original_df.iloc[idx].to_dict(),
                )
            )

        return ClusteringResponse(
            dataset_id=dataset_id,
            algorithm=request.algorithm.value,
            total_rows_analyzed=n_samples,
            cluster_count=valid_cluster_count,
            noise_count=noise_count,
            noise_percentage=noise_pct,
            clusters=cluster_summaries,
            cluster_centers=cluster_centers_dict,
            evaluation=eval_metrics,
            sample_assignments=sample_assignments,
            preprocessing_summary=prep.summary,
            execution_duration_ms=round(duration_ms, 2),
            warnings=warnings,
        )
