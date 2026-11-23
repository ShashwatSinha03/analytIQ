"""Candidate detection for datetime and identifier columns."""

import re
from typing import Tuple
import pandas as pd

DATE_KEYWORDS = {"date", "time", "timestamp", "created", "updated", "year", "month", "day", "dob"}
ID_KEYWORDS = {"id", "uuid", "guid", "key", "code", "pk", "sku", "hash", "token"}


def is_candidate_datetime(series: pd.Series, col_name: str) -> bool:
    """Infer whether a column represents temporal/datetime data without converting source values."""
    # 1. Native pandas datetime dtype
    if pd.api.types.is_datetime64_any_dtype(series):
        return True

    # 2. Only check non-null string/object columns
    non_nulls = series.dropna()
    if len(non_nulls) == 0:
        return False

    # Pure numeric types with standard ranges are typically not dates unless named specifically
    if pd.api.types.is_numeric_dtype(series):
        col_lower = col_name.lower()
        if any(kw in col_lower for kw in ["year"]):
            # Check if 4-digit years between 1800 and 2100
            valid_years = non_nulls[(non_nulls >= 1800) & (non_nulls <= 2100)]
            if len(valid_years) / len(non_nulls) >= 0.9:
                return True
        return False

    sample = non_nulls.head(50).astype(str)

    # Fast regex filter to avoid expensive pd.to_datetime on arbitrary text
    date_pattern = re.compile(
        r"^\s*(\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2})"
    )
    match_count = sum(1 for val in sample if date_pattern.search(val))
    if match_count / len(sample) >= 0.7:
        try:
            parsed = pd.to_datetime(sample, errors="coerce")
            if parsed.notna().sum() / len(sample) >= 0.7:
                return True
        except Exception:
            pass

    # Keyword heuristic
    col_lower = col_name.lower()
    if any(kw in col_lower for kw in DATE_KEYWORDS):
        try:
            parsed = pd.to_datetime(sample, errors="coerce")
            if parsed.notna().sum() / len(sample) >= 0.8:
                return True
        except Exception:
            pass

    return False


def is_candidate_identifier(
    series: pd.Series, col_name: str, unique_count: int, non_null_count: int
) -> bool:
    """Infer whether a column represents an identifier/key without converting source values."""
    if non_null_count == 0:
        return False

    col_lower = col_name.lower().strip()
    has_id_keyword = any(
        col_lower == kw
        or col_lower.endswith(f"_{kw}")
        or col_lower.endswith(kw)
        or col_lower.startswith(f"{kw}_")
        for kw in ID_KEYWORDS
    )

    uniqueness_ratio = unique_count / non_null_count

    # High uniqueness combined with an ID-suggesting column name
    if has_id_keyword and uniqueness_ratio >= 0.8:
        return True

    # 100% uniqueness without ID keyword: check for sequential keys or UUID/hash-like strings
    if uniqueness_ratio == 1.0 and non_null_count >= 3:
        if pd.api.types.is_integer_dtype(series):
            # Sequential integers like 1, 2, 3...
            sorted_vals = series.dropna().sort_values()
            diffs = sorted_vals.diff().dropna()
            if len(diffs) > 0 and (diffs == 1).all():
                return True
        elif series.dtype == "object":
            sample = series.dropna().head(20).astype(str)
            avg_len = sample.str.len().mean()
            if avg_len >= 8:
                return True

    return False


def infer_column_type(
    series: pd.Series, col_name: str, unique_count: int, non_null_count: int
) -> str:
    """Determine best-fit analytical data type."""
    if non_null_count == 0:
        return "text"

    if pd.api.types.is_bool_dtype(series):
        return "boolean"

    if pd.api.types.is_numeric_dtype(series):
        return "numeric"

    if is_candidate_datetime(series, col_name):
        return "datetime"

    # High cardinality text vs categorical
    unique_ratio = unique_count / non_null_count
    if unique_count > 100 and unique_ratio > 0.5:
        return "text"

    return "categorical"
