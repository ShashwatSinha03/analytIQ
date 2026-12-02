"""Preprocessing and feature engineering pipeline for machine learning."""

from typing import Any, Dict, List, Optional, Set, Tuple
import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler

from app.core.config import get_settings
from app.core.exceptions import MLValidationException
from app.schemas.dataset import DatasetMetadata
from app.schemas.ml import MissingValueStrategy, PreprocessingSummary, ScalingMethod
from app.schemas.profiling import ColumnProfile, DatasetProfile


class PreprocessedData:
    """Encapsulates preprocessed feature matrix, scaler, and row mapping provenance."""

    def __init__(
        self,
        X: np.ndarray,
        feature_names: List[str],
        original_df: pd.DataFrame,
        original_indices: List[int],
        scaler: Optional[Any],
        numeric_feature_names: List[str],
        summary: PreprocessingSummary,
        warnings: List[str],
    ):
        self.X = X
        self.feature_names = feature_names
        self.original_df = original_df
        self.original_indices = original_indices
        self.scaler = scaler
        self.numeric_feature_names = numeric_feature_names
        self.summary = summary
        self.warnings = warnings


class MLPreprocessor:
    """Robust, reproducible data preprocessing for unsupervised ML models."""

    @classmethod
    def preprocess(
        cls,
        df: pd.DataFrame,
        metadata: DatasetMetadata,
        profile: DatasetProfile,
        requested_features: Optional[List[str]] = None,
        scaling_method: ScalingMethod = ScalingMethod.STANDARD,
        missing_value_strategy: MissingValueStrategy = MissingValueStrategy.MEDIAN_IMPUTE,
    ) -> PreprocessedData:
        """Execute deterministic preprocessing pipeline on raw dataset."""
        settings = get_settings()
        warnings: List[str] = []
        notes: List[str] = []
        initial_rows = len(df)

        # 1. Dataset size bounds check
        if initial_rows == 0:
            raise MLValidationException("Cannot perform ML operations on an empty dataset.")
        if initial_rows < 2:
            raise MLValidationException(
                f"Dataset contains only {initial_rows} observation. At least 2 observations are required."
            )
        if initial_rows > settings.ML_MAX_ROWS:
            raise MLValidationException(
                f"Dataset row count ({initial_rows:,}) exceeds maximum permitted ML limit of {settings.ML_MAX_ROWS:,} rows."
            )

        # 2. Build column lookup map from statistical profile
        col_map: Dict[str, ColumnProfile] = {col.name: col for col in profile.columns}
        valid_col_names = set(df.columns)

        # 3. Feature Selection & Validation
        selected_features: List[str] = []
        dropped_features: List[str] = []

        if requested_features is not None:
            if not requested_features:
                raise MLValidationException("Explicit features list cannot be empty.")

            # Check duplicate requested features
            if len(requested_features) != len(set(requested_features)):
                raise MLValidationException("Duplicate feature names found in requested features list.")

            if len(requested_features) > settings.ML_MAX_FEATURES:
                raise MLValidationException(
                    f"Requested feature count ({len(requested_features)}) exceeds maximum permitted of {settings.ML_MAX_FEATURES}."
                )

            for feat in requested_features:
                if feat not in valid_col_names:
                    raise MLValidationException(f"Requested feature '{feat}' does not exist in dataset.")

                prof = col_map.get(feat)
                if prof and prof.candidate_identifier:
                    raise MLValidationException(
                        f"Column '{feat}' is an inferred primary key or unique identifier and cannot be used as an ML feature."
                    )

                selected_features.append(feat)
        else:
            # Conservative automatic feature selection
            for col_name in df.columns:
                prof = col_map.get(col_name)
                if not prof:
                    dropped_features.append(col_name)
                    continue

                if prof.candidate_identifier:
                    dropped_features.append(col_name)
                    notes.append(f"Excluded candidate identifier column '{col_name}'.")
                    continue

                if prof.candidate_datetime or prof.inferred_type == "datetime":
                    dropped_features.append(col_name)
                    notes.append(f"Excluded datetime column '{col_name}' from default feature set.")
                    continue

                if prof.inferred_type == "numeric":
                    selected_features.append(col_name)
                elif prof.inferred_type == "categorical":
                    # Include low-cardinality categoricals (<= 10 unique categories)
                    if prof.unique_count <= 10:
                        selected_features.append(col_name)
                    else:
                        dropped_features.append(col_name)
                        notes.append(
                            f"Excluded categorical column '{col_name}' due to cardinality ({prof.unique_count} > 10)."
                        )
                else:
                    dropped_features.append(col_name)

        if not selected_features:
            raise MLValidationException(
                "No suitable numeric or low-cardinality categorical features available for ML."
            )

        # Work on a copy with preserved original index
        work_df = df[selected_features].copy()
        work_df["_analytiq_orig_idx"] = np.arange(len(df))

        # 4. Handle infinite values in numeric columns
        for col_name in selected_features:
            if pd.api.types.is_numeric_dtype(work_df[col_name]):
                vals = work_df[col_name]
                inf_mask = vals.notna() & np.isinf(vals)
                if inf_mask.any():
                    work_df.loc[inf_mask, col_name] = np.nan
                    warnings.append(f"Infinite values detected in column '{col_name}' and replaced with NaN.")

        # 5. Missing value handling
        if missing_value_strategy == MissingValueStrategy.DROP:
            work_df = work_df.dropna(subset=selected_features)
            dropped_rows = initial_rows - len(work_df)
            notes.append(f"Dropped {dropped_rows} rows containing missing values.")
        else:
            # Imputation
            dropped_rows = 0
            for col_name in selected_features:
                if pd.api.types.is_numeric_dtype(work_df[col_name]):
                    if work_df[col_name].isna().all():
                        # Entire column is null, cannot impute
                        selected_features.remove(col_name)
                        dropped_features.append(col_name)
                        warnings.append(f"Column '{col_name}' dropped because all values are missing.")
                        continue

                    if missing_value_strategy == MissingValueStrategy.MEDIAN_IMPUTE:
                        fill_val = work_df[col_name].median()
                    else:  # MEAN_IMPUTE
                        fill_val = work_df[col_name].mean()

                    work_df[col_name] = work_df[col_name].fillna(fill_val)
                else:
                    # Categorical mode imputation
                    mode_series = work_df[col_name].mode(dropna=True)
                    fill_val = mode_series.iloc[0] if not mode_series.empty else "missing"
                    work_df[col_name] = work_df[col_name].fillna(fill_val)

        if len(work_df) < 2:
            raise MLValidationException(
                f"Only {len(work_df)} observation(s) remaining after missing value handling. At least 2 are required."
            )

        # 6. Constant Column Detection and High-Cardinality Drop
        final_selected: List[str] = []
        numeric_features: List[str] = []
        categorical_features: List[str] = []

        for col_name in selected_features:
            n_unique = work_df[col_name].nunique(dropna=False)
            if n_unique <= 1:
                dropped_features.append(col_name)
                warnings.append(f"Dropped constant column '{col_name}' (zero variance).")
                continue

            if pd.api.types.is_numeric_dtype(work_df[col_name]):
                final_selected.append(col_name)
                numeric_features.append(col_name)
            else:
                if n_unique > settings.ML_HIGH_CARDINALITY_THRESHOLD:
                    dropped_features.append(col_name)
                    warnings.append(
                        f"Dropped high-cardinality categorical column '{col_name}' "
                        f"({n_unique} distinct values > threshold {settings.ML_HIGH_CARDINALITY_THRESHOLD})."
                    )
                else:
                    final_selected.append(col_name)
                    categorical_features.append(col_name)

        if not final_selected:
            raise MLValidationException("All selected features were dropped due to being constant or high cardinality.")

        # 7. Categorical Encoding (One-Hot)
        encoded_dfs = []
        encoded_names: List[str] = []

        if numeric_features:
            num_df = work_df[numeric_features].astype(float)
            encoded_dfs.append(num_df)
            encoded_names.extend(numeric_features)

        if categorical_features:
            cat_df = pd.get_dummies(
                work_df[categorical_features].astype(str),
                drop_first=False,
                dtype=float,
            )
            encoded_dfs.append(cat_df)
            encoded_names.extend(cat_df.columns.tolist())

        X_df = pd.concat(encoded_dfs, axis=1)

        # Dimension explosion check
        if len(encoded_names) > settings.ML_MAX_ENCODED_DIMENSIONS:
            raise MLValidationException(
                f"Feature encoding produced {len(encoded_names)} dimensions, exceeding limit of {settings.ML_MAX_ENCODED_DIMENSIONS}."
            )

        # 8. Feature Scaling
        X_raw = X_df.values.astype(float)
        scaler = None

        if scaling_method == ScalingMethod.STANDARD:
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X_raw)
        elif scaling_method == ScalingMethod.ROBUST:
            scaler = RobustScaler()
            X_scaled = scaler.fit_transform(X_raw)
        elif scaling_method == ScalingMethod.MINMAX:
            scaler = MinMaxScaler()
            X_scaled = scaler.fit_transform(X_raw)
        else:  # NONE
            X_scaled = X_raw

        # 9. Extract original retained rows and row indices
        original_indices = work_df["_analytiq_orig_idx"].tolist()
        original_df_retained = df if dropped_rows == 0 else df.iloc[original_indices]

        summary = PreprocessingSummary(
            initial_rows=initial_rows,
            processed_rows=len(work_df),
            dropped_rows=dropped_rows,
            selected_features=final_selected,
            dropped_features=dropped_features,
            encoded_feature_names=encoded_names,
            encoded_dimension=len(encoded_names),
            scaling_applied=scaling_method.value,
            missing_value_handling=missing_value_strategy.value,
            notes=notes,
        )

        return PreprocessedData(
            X=X_scaled,
            feature_names=encoded_names,
            original_df=original_df_retained,
            original_indices=original_indices,
            scaler=scaler,
            numeric_feature_names=numeric_features,
            summary=summary,
            warnings=warnings,
        )
