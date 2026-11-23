"""Statistical computation engine for correlation, covariance, and group comparisons."""

import math
from typing import Any, Dict, List, Optional, Tuple
import duckdb
import numpy as np
from scipy import stats
from app.analytics.query_builder import quote_identifier
from app.analytics.query_planner import PlannedQuery
from app.schemas.analytics import CorrelationMethod, StatisticalAnalysisResult


def _clean_stat_float(val: object) -> Optional[float]:
    """Clean and round floating point results, ensuring JSON safety."""
    if val is None or math.isnan(val) or math.isinf(val):
        return None
    return round(float(val), 4)


def compute_correlation_analysis(
    con: duckdb.DuckDBPyConnection,
    plan: PlannedQuery,
) -> Tuple[StatisticalAnalysisResult, List[Dict[str, Any]], List[str]]:
    """Compute pairwise Pearson, Spearman correlation or covariance with non-causal interpretation."""
    corr_req = plan.correlation
    warnings: List[str] = list(plan.warnings)

    x_col = corr_req.x_column
    y_col = corr_req.y_column
    method = corr_req.method

    x_q = quote_identifier(x_col)
    y_q = quote_identifier(y_col)

    # Fetch paired non-null rows
    query = f"SELECT {x_q}, {y_q} FROM dataset_table WHERE {x_q} IS NOT NULL AND {y_q} IS NOT NULL"
    df = con.execute(query).df()

    sample_size = len(df)
    if sample_size < 2:
        warnings.append(f"Sample size N={sample_size} is insufficient to calculate correlation (minimum N=2 required).")
        stat_res = StatisticalAnalysisResult(
            analysis_type="correlation" if method != CorrelationMethod.COVARIANCE else "covariance",
            method=method.value,
            sample_size=sample_size,
            coefficient=None,
            p_value=None,
            interpretation="Insufficient valid paired observations to calculate association.",
        )
        return stat_res, [], warnings

    x_vals = df[x_col].to_numpy(dtype=float)
    y_vals = df[y_col].to_numpy(dtype=float)

    # Check for zero variance
    var_x = np.var(x_vals, ddof=1)
    var_y = np.var(y_vals, ddof=1)

    if var_x == 0.0 or var_y == 0.0:
        zero_cols = []
        if var_x == 0.0:
            zero_cols.append(x_col)
        if var_y == 0.0:
            zero_cols.append(y_col)
        warnings.append(
            f"Zero variance detected in variable(s): {', '.join(zero_cols)}. "
            f"Correlation is mathematically undefined for constant series."
        )
        stat_res = StatisticalAnalysisResult(
            analysis_type="correlation" if method != CorrelationMethod.COVARIANCE else "covariance",
            method=method.value,
            sample_size=sample_size,
            coefficient=None,
            p_value=None,
            interpretation="Correlation is undefined because one or both variables are constant.",
        )
        return stat_res, [], warnings

    coef: Optional[float] = None
    p_val: Optional[float] = None
    interpretation: str = ""

    if method == CorrelationMethod.PEARSON:
        r, p = stats.pearsonr(x_vals, y_vals)
        coef = _clean_stat_float(r)
        p_val = _clean_stat_float(p)

        strength = "weak" if abs(r) < 0.3 else "moderate" if abs(r) < 0.7 else "strong"
        direction = "positive" if r > 0 else "negative" if r < 0 else "neutral"
        interpretation = (
            f"Observed Pearson correlation coefficient r = {coef} (p = {p_val}) indicates a {strength} {direction} "
            f"linear association across N = {sample_size:,} observations. "
            f"Note: Correlation reflects statistical association only and does not establish causation."
        )

    elif method == CorrelationMethod.SPEARMAN:
        res = stats.spearmanr(x_vals, y_vals)
        coef = _clean_stat_float(res.statistic)
        p_val = _clean_stat_float(res.pvalue)

        strength = "weak" if abs(res.statistic) < 0.3 else "moderate" if abs(res.statistic) < 0.7 else "strong"
        direction = "positive" if res.statistic > 0 else "negative" if res.statistic < 0 else "neutral"
        interpretation = (
            f"Observed Spearman rank correlation rho = {coef} (p = {p_val}) indicates a {strength} {direction} "
            f"monotonic relationship across N = {sample_size:,} observations. "
            f"Note: Monotonic association does not establish a causal mechanism."
        )

    elif method == CorrelationMethod.COVARIANCE:
        cov_matrix = np.cov(x_vals, y_vals, ddof=1)
        cov_val = float(cov_matrix[0][1])
        coef = _clean_stat_float(cov_val)
        interpretation = (
            f"Sample covariance = {coef} across N = {sample_size:,} observations. "
            f"Covariance measures joint variability direction without normalization."
        )

    stat_result = StatisticalAnalysisResult(
        analysis_type="correlation" if method != CorrelationMethod.COVARIANCE else "covariance",
        method=method.value,
        sample_size=sample_size,
        coefficient=coef,
        p_value=p_val,
        interpretation=interpretation,
    )

    result_rows = [
        {
            "x_column": x_col,
            "y_column": y_col,
            "method": method.value,
            "sample_size": sample_size,
            "coefficient": coef,
            "p_value": p_val,
        }
    ]

    return stat_result, result_rows, warnings


def compute_group_comparison(
    con: duckdb.DuckDBPyConnection,
    plan: PlannedQuery,
) -> Tuple[StatisticalAnalysisResult, List[Dict[str, Any]], List[str]]:
    """Compute group-level descriptive statistical comparisons."""
    comp_req = plan.comparison
    warnings: List[str] = list(plan.warnings)

    m_col = comp_req.metric_column
    g_col = comp_req.group_column

    m_q = quote_identifier(m_col)
    g_q = quote_identifier(g_col)

    query = (
        f"SELECT {g_q} AS group_value, "
        f"COUNT({m_q}) AS count, "
        f"AVG({m_q}) AS mean, "
        f"MEDIAN({m_q}) AS median, "
        f"STDDEV_SAMP({m_q}) AS std, "
        f"VAR_SAMP({m_q}) AS variance, "
        f"MIN({m_q}) AS min, "
        f"MAX({m_q}) AS max "
        f"FROM dataset_table "
        f"WHERE {g_q} IS NOT NULL AND {m_q} IS NOT NULL "
        f"GROUP BY {g_q} "
        f"ORDER BY {g_q}"
    )

    cursor = con.execute(query)
    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()

    result_rows: List[Dict[str, Any]] = []
    total_samples = 0
    for row in rows:
        row_dict: Dict[str, Any] = {}
        for col_name, val in zip(columns, row):
            if isinstance(val, (int, float)):
                row_dict[col_name] = _clean_stat_float(val) if isinstance(val, float) else val
            else:
                row_dict[col_name] = val
        if row_dict.get("count"):
            total_samples += int(row_dict["count"])
        result_rows.append(row_dict)

    stat_result = StatisticalAnalysisResult(
        analysis_type="group_comparison",
        method="descriptive_comparison",
        sample_size=total_samples,
        coefficient=None,
        p_value=None,
        interpretation=(
            f"Descriptive statistical comparison of '{m_col}' across {len(result_rows)} groups of '{g_col}'. "
            f"Summary reflects observed group differences; does not infer causality."
        ),
    )

    return stat_result, result_rows, warnings
