"""Anomaly detection algorithms (Isolation Forest and Robust Statistical Baseline)."""

from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd
from scipy.stats import median_abs_deviation
from sklearn.ensemble import IsolationForest

from app.core.exceptions import MLExecutionException
from app.ml.preprocessing import PreprocessedData
from app.schemas.ml import (
    AnomalyAlgorithm,
    AnomalyDetectionRequest,
    AnomalyDetectionResponse,
    AnomalyRecord,
)


def compute_robust_z_scores(df_numeric: pd.DataFrame) -> Tuple[np.ndarray, Dict[str, float], Dict[str, float]]:
    """Compute modified Z-scores based on median and median absolute deviation (MAD)."""
    medians: Dict[str, float] = {}
    mads: Dict[str, float] = {}
    z_scores_list = []

    for col in df_numeric.columns:
        vals = df_numeric[col].values.astype(float)
        med = float(np.nanmedian(vals))
        mad = float(median_abs_deviation(vals, nan_policy="omit"))

        medians[col] = med
        mads[col] = mad

        if mad > 1e-9:
            # 0.6745 consistency factor for normal distribution
            z_col = 0.6745 * np.abs(vals - med) / mad
        else:
            # Fallback if MAD is zero: use standard deviation if positive
            std = float(np.nanstd(vals))
            if std > 1e-9:
                z_col = np.abs(vals - med) / std
            else:
                z_col = np.zeros_like(vals)

        z_scores_list.append(z_col)

    if z_scores_list:
        z_matrix = np.column_stack(z_scores_list)
    else:
        z_matrix = np.zeros((len(df_numeric), 0))

    return z_matrix, medians, mads


class AnomalyDetector:
    """Executes validated anomaly detection and feature contribution heuristics."""

    @classmethod
    def detect_anomalies(
        cls,
        prep: PreprocessedData,
        dataset_id: str,
        request: AnomalyDetectionRequest,
        duration_ms: float,
    ) -> AnomalyDetectionResponse:
        """Fit requested anomaly detection model and assemble structured response."""
        warnings = list(prep.warnings)
        warnings.append(
            "Flagged anomalies are unusual observations relative to the empirical feature distribution. "
            "They indicate statistical outliers requiring investigation and must not be assumed to be errors or fraud."
        )

        n_samples = len(prep.X)
        orig_numeric_df = prep.original_df[prep.numeric_feature_names].copy() if prep.numeric_feature_names else pd.DataFrame(index=prep.original_df.index)
        z_matrix, medians, mads = compute_robust_z_scores(orig_numeric_df) if not orig_numeric_df.empty else (np.zeros((n_samples, 0)), {}, {})

        anomalies_list: List[AnomalyRecord] = []

        try:
            if request.algorithm == AnomalyAlgorithm.ISOLATION_FOREST:
                # 1. Isolation Forest
                contamination = request.contamination if request.contamination is not None else 0.05
                n_estimators = request.n_estimators if request.n_estimators is not None else 100
                random_state = request.random_state if request.random_state is not None else 42

                clf = IsolationForest(
                    n_estimators=n_estimators,
                    contamination=contamination,
                    random_state=random_state,
                    n_jobs=1,
                )
                preds = clf.fit_predict(prep.X)
                # score_samples returns negative anomaly score (lower is more anomalous)
                raw_scores = -clf.score_samples(prep.X)

                # Normalize score to [0, 1] range for interpretability
                min_s, max_s = raw_scores.min(), raw_scores.max()
                if max_s > min_s:
                    norm_scores = (raw_scores - min_s) / (max_s - min_s)
                else:
                    norm_scores = np.ones_like(raw_scores) * 0.5

                for idx in range(n_samples):
                    if preds[idx] == -1:  # Flagged anomaly
                        orig_idx = prep.original_indices[idx]
                        orig_row_dict = prep.original_df.iloc[idx].to_dict()

                        # Contributing features heuristic based on robust Z-score
                        contributing = []
                        if z_matrix.shape[1] > 0:
                            row_z = z_matrix[idx]
                            for f_idx, col_name in enumerate(orig_numeric_df.columns):
                                z_val = float(row_z[f_idx])
                                if z_val >= 2.0:  # Noticeable deviation
                                    val = orig_row_dict.get(col_name)
                                    med = medians.get(col_name, 0.0)
                                    direction = "above median" if val > med else "below median"
                                    contributing.append({
                                        "feature": col_name,
                                        "value": round(float(val), 4) if isinstance(val, (int, float)) else val,
                                        "robust_z_score": round(z_val, 2),
                                        "deviation": direction,
                                    })
                            # Sort contributing features by highest deviation
                            contributing.sort(key=lambda x: x["robust_z_score"], reverse=True)

                        top_contrib = contributing[:3]
                        if top_contrib:
                            contrib_desc = ", ".join(
                                [f"{c['feature']} ({c['value']}) {c['deviation']} [z={c['robust_z_score']}]" for c in top_contrib]
                            )
                            explanation = (
                                f"Observation has high multivariate isolation score ({norm_scores[idx]:.3f}). "
                                f"Notable supporting feature indicators: {contrib_desc}."
                            )
                        else:
                            explanation = (
                                f"Observation isolated across complex multivariate interactions (score: {norm_scores[idx]:.3f}) "
                                "without extreme single-feature deviations."
                            )

                        anomalies_list.append(
                            AnomalyRecord(
                                row_index=orig_idx,
                                is_anomaly=True,
                                anomaly_score=round(float(norm_scores[idx]), 4),
                                original_features=orig_row_dict,
                                contributing_features=top_contrib,
                                explanation=explanation,
                            )
                        )

            elif request.algorithm == AnomalyAlgorithm.ROBUST_ZSCORE:
                # 2. Robust Statistical Baseline (Median Absolute Deviation)
                threshold = request.z_score_threshold if request.z_score_threshold is not None else 3.0

                if z_matrix.shape[1] == 0:
                    raise MLExecutionException(
                        "Robust Z-Score requires at least one continuous numeric feature with non-zero variance."
                    )

                max_z_per_row = np.max(z_matrix, axis=1)

                for idx in range(n_samples):
                    max_z = float(max_z_per_row[idx])
                    if max_z >= threshold:
                        orig_idx = prep.original_indices[idx]
                        orig_row_dict = prep.original_df.iloc[idx].to_dict()

                        contributing = []
                        row_z = z_matrix[idx]
                        for f_idx, col_name in enumerate(orig_numeric_df.columns):
                            z_val = float(row_z[f_idx])
                            if z_val >= threshold:
                                val = orig_row_dict.get(col_name)
                                med = medians.get(col_name, 0.0)
                                direction = "above median" if val > med else "below median"
                                contributing.append({
                                    "feature": col_name,
                                    "value": round(float(val), 4) if isinstance(val, (int, float)) else val,
                                    "robust_z_score": round(z_val, 2),
                                    "deviation": direction,
                                })

                        contributing.sort(key=lambda x: x["robust_z_score"], reverse=True)
                        contrib_desc = ", ".join(
                            [f"{c['feature']} ({c['value']}) [z={c['robust_z_score']}]" for c in contributing]
                        )
                        explanation = (
                            f"Observation exceeded robust Z-score threshold {threshold:.1f} (max score: {max_z:.2f}). "
                            f"Flagged features: {contrib_desc}."
                        )

                        anomalies_list.append(
                            AnomalyRecord(
                                row_index=orig_idx,
                                is_anomaly=True,
                                anomaly_score=round(max_z, 4),
                                original_features=orig_row_dict,
                                contributing_features=contributing,
                                explanation=explanation,
                            )
                        )

        except Exception as err:
            raise MLExecutionException(f"Anomaly detection failed: {str(err)}")

        # Sort anomalies by score descending
        anomalies_list.sort(key=lambda a: a.anomaly_score, reverse=True)

        total_anomalies = len(anomalies_list)
        pct = round((total_anomalies / n_samples) * 100.0, 2) if n_samples > 0 else 0.0

        # Apply output limit
        limit = request.limit if request.limit is not None else 100
        returned_anomalies = anomalies_list[:limit]

        return AnomalyDetectionResponse(
            dataset_id=dataset_id,
            algorithm=request.algorithm.value,
            total_rows_analyzed=n_samples,
            anomalies_detected=total_anomalies,
            anomaly_percentage=pct,
            preprocessing_summary=prep.summary,
            anomalies=returned_anomalies,
            execution_duration_ms=round(duration_ms, 2),
            warnings=warnings,
        )
