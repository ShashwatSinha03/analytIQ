"""Categorical profiling module for distinct frequency distributions."""

from typing import List, Optional
import pandas as pd
from app.core.config import get_settings
from app.schemas.profiling import CategoricalSummary, CategoricalValueFrequency


def calculate_categorical_summary(
    series: pd.Series, top_k: Optional[int] = None
) -> CategoricalSummary:
    """Calculate frequency counts and top categories for a series."""
    settings = get_settings()
    limit = top_k or settings.CATEGORICAL_TOP_K

    valid_values = series.dropna()
    total_valid = len(valid_values)

    if total_valid == 0:
        return CategoricalSummary(top_values=[], is_high_cardinality=False)

    # Value counts
    val_counts = valid_values.value_counts()
    unique_count = len(val_counts)

    # High cardinality heuristic: over 50 unique items and ratio > 0.3
    unique_ratio = unique_count / total_valid if total_valid > 0 else 0
    is_high_cardinality = (unique_count > 50 and unique_ratio > 0.3) or unique_count > 500

    top_items: List[CategoricalValueFrequency] = []
    for val, count in val_counts.head(limit).items():
        pct = round((count / total_valid) * 100, 2) if total_valid > 0 else 0.0
        # Convert value to clean string representation
        str_val = str(val) if not pd.isna(val) else "<NA>"
        # Truncate overly long values
        if len(str_val) > 100:
            str_val = str_val[:97] + "..."

        top_items.append(
            CategoricalValueFrequency(
                value=str_val,
                count=int(count),
                percentage=pct,
            )
        )

    return CategoricalSummary(
        top_values=top_items,
        is_high_cardinality=is_high_cardinality,
    )
