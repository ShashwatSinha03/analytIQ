"""Unit tests for profiling modules: numeric, categorical, datetime/id, and quality."""

import pandas as pd
import pytest
from app.profiling.categorical import calculate_categorical_summary
from app.profiling.datetime_id import (
    infer_column_type,
    is_candidate_datetime,
    is_candidate_identifier,
)
from app.profiling.numeric import calculate_numeric_summary
from app.profiling.quality import evaluate_dataset_quality


def test_numeric_summary_calculation() -> None:
    """Verify numeric calculations for standard numeric series."""
    series = pd.Series([10.0, 20.0, 30.0, 40.0, 50.0])
    summary = calculate_numeric_summary(series)

    assert summary is not None
    assert summary.mean == 30.0
    assert summary.median == 30.0
    assert summary.min == 10.0
    assert summary.max == 50.0
    assert summary.q25 == 20.0
    assert summary.q75 == 40.0
    assert summary.std == pytest.approx(15.8114, rel=1e-3)


def test_numeric_summary_with_all_nulls() -> None:
    """Verify numeric calculations handle series with no valid numbers gracefully."""
    series = pd.Series([None, None, float("nan")])
    summary = calculate_numeric_summary(series)
    assert summary is None


def test_categorical_summary_and_top_k() -> None:
    """Verify categorical frequencies and top_k limiting."""
    data = ["apple"] * 10 + ["banana"] * 5 + ["cherry"] * 2 + ["date"] * 1
    series = pd.Series(data)
    summary = calculate_categorical_summary(series, top_k=2)

    assert len(summary.top_values) == 2
    assert summary.top_values[0].value == "apple"
    assert summary.top_values[0].count == 10
    assert summary.top_values[0].percentage == pytest.approx(55.56, rel=1e-2)
    assert summary.is_high_cardinality is False


def test_datetime_candidate_detection() -> None:
    """Verify candidate datetime inference from ISO formats and column names."""
    iso_dates = pd.Series(["2023-01-01", "2023-01-02", "2023-01-03", "2023-01-04"])
    assert is_candidate_datetime(iso_dates, "event_timestamp") is True

    plain_numbers = pd.Series([100, 200, 300, 400])
    assert is_candidate_datetime(plain_numbers, "amount") is False

    plain_text = pd.Series(["hello", "world", "sample", "test"])
    assert is_candidate_datetime(plain_text, "description") is False


def test_identifier_candidate_detection() -> None:
    """Verify candidate identifier detection on unique sequences and ID columns."""
    unique_ids = pd.Series(["user_1", "user_2", "user_3"])
    assert is_candidate_identifier(unique_ids, "user_id", unique_count=3, non_null_count=3) is True

    repeated_vals = pd.Series(["cat", "dog", "cat"])
    assert is_candidate_identifier(repeated_vals, "category", unique_count=2, non_null_count=3) is False


def test_quality_diagnostics_constant_and_empty_columns() -> None:
    """Verify quality checks flag constant and completely empty columns."""
    df = pd.DataFrame({
        "all_null": [None, None, None],
        "constant_col": ["active", "active", "active"],
        "normal_col": [1, 2, 3],
    })

    warnings = evaluate_dataset_quality(df, duplicate_rows_count=0, duplicate_rows_pct=0.0)
    warning_codes = {w.code: w for w in warnings}

    assert "EMPTY_COLUMN" in warning_codes
    assert warning_codes["EMPTY_COLUMN"].column == "all_null"
    assert warning_codes["EMPTY_COLUMN"].severity == "error"

    assert "CONSTANT_COLUMN" in warning_codes
    assert warning_codes["CONSTANT_COLUMN"].column == "constant_col"
