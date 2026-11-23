"""Data-quality evaluation module for generating evidence-backed diagnostics."""

from typing import List, Tuple
import pandas as pd
from app.schemas.profiling import QualityWarning


def evaluate_dataset_quality(
    df: pd.DataFrame, duplicate_rows_count: int, duplicate_rows_pct: float
) -> List[QualityWarning]:
    """Inspect dataset-level anomalies and quality concerns."""
    warnings: List[QualityWarning] = []
    total_rows = len(df)

    # 1. Duplicate rows
    if duplicate_rows_count > 0:
        warnings.append(
            QualityWarning(
                code="DUPLICATE_ROWS",
                severity="warning",
                column=None,
                message=(
                    f"Dataset contains {duplicate_rows_count:,} duplicate rows "
                    f"({duplicate_rows_pct:.1f}% of total rows)."
                ),
            )
        )

    # 2. Per-column quality checks
    for col in df.columns:
        series = df[col]
        non_null_count = int(series.notna().sum())
        null_count = total_rows - non_null_count
        null_pct = round((null_count / total_rows) * 100, 2) if total_rows > 0 else 0.0
        unique_count = int(series.nunique(dropna=True))

        # Empty column
        if null_count == total_rows:
            warnings.append(
                QualityWarning(
                    code="EMPTY_COLUMN",
                    severity="error",
                    column=str(col),
                    message=f"Column '{col}' is entirely empty (100% missing values).",
                )
            )
            continue

        # High missingness
        if null_pct >= 20.0:
            warnings.append(
                QualityWarning(
                    code="HIGH_MISSING_VALUES",
                    severity="warning",
                    column=str(col),
                    message=(
                        f"Column '{col}' has {null_pct:.1f}% missing values "
                        f"({null_count:,} out of {total_rows:,} rows)."
                    ),
                )
            )

        # Constant column
        if unique_count == 1 and non_null_count > 1:
            first_val = series.dropna().iloc[0]
            warnings.append(
                QualityWarning(
                    code="CONSTANT_COLUMN",
                    severity="warning",
                    column=str(col),
                    message=(
                        f"Column '{col}' contains only a single constant value "
                        f"across all {non_null_count:,} entries ('{str(first_val)[:30]}')."
                    ),
                )
            )

        # Inconsistent mixed types (e.g. object column containing numeric strings mixed with text)
        if series.dtype == "object" and non_null_count > 10:
            sample = series.dropna().head(100)
            numeric_parsed = pd.to_numeric(sample, errors="coerce")
            num_numeric = int(numeric_parsed.notna().sum())
            if 0.1 <= (num_numeric / len(sample)) <= 0.9:
                warnings.append(
                    QualityWarning(
                        code="INCONSISTENT_TYPES",
                        severity="warning",
                        column=str(col),
                        message=(
                            f"Column '{col}' contains inconsistent mixed types "
                            f"({num_numeric}% numeric-like values mixed with non-numeric text)."
                        ),
                    )
                )

        # High cardinality in categorical column
        if series.dtype == "object" and non_null_count > 50:
            unique_ratio = unique_count / non_null_count
            if unique_ratio > 0.6 and unique_count > 50:
                warnings.append(
                    QualityWarning(
                        code="HIGH_CARDINALITY",
                        severity="info",
                        column=str(col),
                        message=(
                            f"Column '{col}' has high cardinality with {unique_count:,} "
                            f"unique values ({unique_ratio * 100:.1f}% uniqueness)."
                        ),
                    )
                )

    return warnings
