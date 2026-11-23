"""Dataset profiling coordinator producing statistical and quality summaries."""

from typing import List, Optional
import pandas as pd
from app.core.config import get_settings
from app.core.logging import get_logger
from app.profiling.categorical import calculate_categorical_summary
from app.profiling.datetime_id import (
    infer_column_type,
    is_candidate_datetime,
    is_candidate_identifier,
)
from app.profiling.numeric import calculate_numeric_summary
from app.profiling.quality import evaluate_dataset_quality
from app.schemas.profiling import ColumnProfile, DatasetProfile

logger = get_logger(__name__)


def profile_dataset(
    dataset_id: str, df: pd.DataFrame, top_k: Optional[int] = None
) -> DatasetProfile:
    """Generate a comprehensive statistical profile of a dataset without mutating the source."""
    total_rows = len(df)
    duplicate_rows_count = int(df.duplicated().sum()) if total_rows > 0 else 0
    duplicate_rows_pct = (
        round((duplicate_rows_count / total_rows) * 100, 2) if total_rows > 0 else 0.0
    )

    column_profiles: List[ColumnProfile] = []

    for col in df.columns:
        series = df[col]
        non_null_count = int(series.notna().sum())
        null_count = total_rows - non_null_count
        null_percentage = (
            round((null_count / total_rows) * 100, 2) if total_rows > 0 else 0.0
        )
        unique_count = int(series.nunique(dropna=True))
        duplicate_count = max(0, non_null_count - unique_count)

        # Detect candidate characteristics
        cand_datetime = is_candidate_datetime(series, str(col))
        cand_identifier = is_candidate_identifier(
            series, str(col), unique_count, non_null_count
        )
        inferred_type = infer_column_type(
            series, str(col), unique_count, non_null_count
        )

        # Numeric summary (for numeric types or columns where numeric calculation is valid)
        numeric_summary = None
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            numeric_summary = calculate_numeric_summary(series)

        # Categorical summary (for categorical, text, boolean, or low-cardinality numeric)
        categorical_summary = None
        if (
            inferred_type in {"categorical", "text", "boolean"}
            or cand_identifier
            or (pd.api.types.is_numeric_dtype(series) and unique_count <= 20)
        ):
            categorical_summary = calculate_categorical_summary(series, top_k=top_k)

        column_profiles.append(
            ColumnProfile(
                name=str(col),
                inferred_type=inferred_type,
                null_count=null_count,
                null_percentage=null_percentage,
                non_null_count=non_null_count,
                unique_count=unique_count,
                duplicate_count=duplicate_count,
                candidate_datetime=cand_datetime,
                candidate_identifier=cand_identifier,
                numeric_summary=numeric_summary,
                categorical_summary=categorical_summary,
            )
        )

    # Evaluate data quality warnings
    warnings = evaluate_dataset_quality(df, duplicate_rows_count, duplicate_rows_pct)

    logger.info(
        "Completed profiling for dataset_id: %s (%d rows, %d columns, %d warnings)",
        dataset_id,
        total_rows,
        len(df.columns),
        len(warnings),
    )

    return DatasetProfile(
        dataset_id=dataset_id,
        duplicate_rows_count=duplicate_rows_count,
        duplicate_rows_percentage=duplicate_rows_pct,
        columns=column_profiles,
        warnings=warnings,
    )
