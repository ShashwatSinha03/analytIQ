"""Numeric profiling module for computing distribution metrics."""

import math
from typing import Optional
import numpy as np
import pandas as pd
from app.schemas.profiling import NumericSummary


def _clean_float(val: object) -> Optional[float]:
    """Ensure float values are finite and JSON-serializable."""
    if val is None or pd.isna(val):
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 4)
    except (TypeError, ValueError):
        return None


def calculate_numeric_summary(series: pd.Series) -> Optional[NumericSummary]:
    """Calculate summary statistics for a numeric pandas series.

    Returns None if the series contains no valid numeric entries.
    """
    # Drop nulls and non-finite values
    valid_nums = pd.to_numeric(series, errors="coerce").dropna()
    valid_nums = valid_nums[np.isfinite(valid_nums)]

    if len(valid_nums) == 0:
        return None

    try:
        mean_val = _clean_float(valid_nums.mean())
        median_val = _clean_float(valid_nums.median())
        # Sample standard deviation with Bessel's correction (ddof=1) requires N >= 2
        std_val = _clean_float(valid_nums.std(ddof=1)) if len(valid_nums) > 1 else None
        min_val = _clean_float(valid_nums.min())
        max_val = _clean_float(valid_nums.max())
        q25_val = _clean_float(valid_nums.quantile(0.25))
        q75_val = _clean_float(valid_nums.quantile(0.75))

        return NumericSummary(
            mean=mean_val,
            median=median_val,
            std=std_val,
            min=min_val,
            max=max_val,
            q25=q25_val,
            q75=q75_val,
        )
    except Exception:
        return None
