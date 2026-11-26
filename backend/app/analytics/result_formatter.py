"""Result serialization, type coercion, and evidence schema assembly."""

import datetime
import math
from typing import Any, Dict, List, Tuple
from app.analytics.query_planner import PlannedQuery
from app.schemas.analytics import AnalyticsResponse, StatisticalAnalysisResult


def sanitize_cell_value(val: object) -> Any:
    """Coerce database cell values into JSON-serializable types."""
    if val is None:
        return None
    if isinstance(val, (datetime.datetime, datetime.date)):
        return val.isoformat()
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return None
        return round(val, 4)
    return val


def format_analytics_result(
    dataset_id: str,
    plan: PlannedQuery,
    cursor_description: List[Tuple[Any, ...]],
    raw_rows: List[Tuple[Any, ...]],
    total_matched_count: int,
    total_matching_records: int,
    duration_ms: float,
    stat_result: StatisticalAnalysisResult = None,
) -> AnalyticsResponse:
    """Format DuckDB execution cursor into standard AnalyticsResponse evidence envelope."""
    result_columns = [desc[0] for desc in cursor_description] if cursor_description else []

    formatted_rows: List[Dict[str, Any]] = []
    for raw_row in raw_rows:
        row_dict: Dict[str, Any] = {}
        for col_name, val in zip(result_columns, raw_row):
            row_dict[col_name] = sanitize_cell_value(val)
        formatted_rows.append(row_dict)

    return AnalyticsResponse(
        dataset_id=dataset_id,
        operation_type=plan.operation_type,
        selected_columns=plan.selected_columns,
        applied_filters=plan.filters,
        aggregations=plan.aggregations,
        grouping_dimensions=plan.group_by,
        time_dimension=plan.time_dimension,
        group_ranking=plan.group_ranking,
        result_columns=result_columns,
        result_rows=formatted_rows,
        total_matching_records=total_matching_records,
        total_rows=total_matched_count,
        returned_rows=len(formatted_rows),
        applied_limit=plan.limit,
        applied_offset=plan.offset,
        execution_duration_ms=round(duration_ms, 2),
        warnings=plan.warnings,
        execution_status="success",
        statistics=stat_result,
    )
