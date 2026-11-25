"""Query planner for validating request semantics, column existence, and type constraints."""

import re
from typing import Dict, List, Optional, Set
from app.analytics.operations import (
    NUMERIC_AGGREGATIONS,
    NUMERIC_TYPES,
    ORDERABLE_AGGREGATIONS,
    ORDERED_COMPARISON_OPERATORS,
    STRING_OPERATORS,
    TEMPORAL_TYPES,
)
from app.core.config import get_settings
from app.core.exceptions import QueryValidationException
from app.schemas.analytics import (
    AggregationClause,
    AggregationFunction,
    AnalyticsRequest,
    FilterClause,
    FilterOperator,
)
from app.schemas.dataset import DatasetMetadata
from app.schemas.profiling import ColumnProfile, DatasetProfile

IDENTIFIER_PATTERN = re.compile(r"^[a-zA-Z0-9_\s\-\.\#\:\/]+$")


class PlannedQuery:
    """Validated query plan ready for SQL building and execution."""

    def __init__(
        self,
        operation_type: str,
        selected_columns: List[str],
        filters: List[FilterClause],
        group_by: List[str],
        aggregations: List[AggregationClause],
        time_dimension: Optional[object],
        correlation: Optional[object],
        comparison: Optional[object],
        group_ranking: Optional[object],
        sort_by: List[object],
        limit: int,
        offset: int,
        timeout_seconds: Optional[float],
        warnings: List[str],
    ):
        self.operation_type = operation_type
        self.selected_columns = selected_columns
        self.filters = filters
        self.group_by = group_by
        self.aggregations = aggregations
        self.time_dimension = time_dimension
        self.correlation = correlation
        self.comparison = comparison
        self.group_ranking = group_ranking
        self.sort_by = sort_by
        self.limit = limit
        self.offset = offset
        self.timeout_seconds = timeout_seconds
        self.warnings = warnings


class QueryPlanner:
    """Plans and strictly validates analytical requests against dataset schema metadata."""

    @staticmethod
    def _validate_identifier_safety(name: str) -> None:
        """Ensure column and alias names do not contain SQL injection tokens."""
        if not name or not IDENTIFIER_PATTERN.match(name) or ";" in name or "--" in name or "/*" in name:
            raise QueryValidationException(f"Invalid identifier or column name '{name}'.")

    @classmethod
    def plan(
        cls,
        request: AnalyticsRequest,
        metadata: DatasetMetadata,
        profile: DatasetProfile,
    ) -> PlannedQuery:
        """Validate and compile an analytical request into an executable plan."""
        settings = get_settings()
        warnings: List[str] = []

        # Index dataset columns by name
        col_map: Dict[str, ColumnProfile] = {col.name: col for col in profile.columns}
        valid_col_names = set(col_map.keys())

        # 1. Validate Columns Selection
        selected_cols = request.columns or []
        for col_name in selected_cols:
            cls._validate_identifier_safety(col_name)
            if col_name not in valid_col_names:
                raise QueryValidationException(
                    f"Selected column '{col_name}' does not exist in dataset. "
                    f"Available columns: {', '.join(sorted(valid_col_names))}"
                )

        # 2. Validate Group By
        group_by_cols = request.group_by or []
        for col_name in group_by_cols:
            cls._validate_identifier_safety(col_name)
            if col_name not in valid_col_names:
                raise QueryValidationException(
                    f"Grouping column '{col_name}' does not exist in dataset."
                )

        # 3. Validate Filters
        filter_clauses = request.filters or []
        for flt in filter_clauses:
            cls._validate_identifier_safety(flt.column)
            if flt.column not in valid_col_names:
                raise QueryValidationException(
                    f"Filter column '{flt.column}' does not exist in dataset."
                )
            col_info = col_map[flt.column]

            # Operator specific validations
            if flt.operator == FilterOperator.BETWEEN:
                if not isinstance(flt.value, list) or len(flt.value) != 2:
                    raise QueryValidationException(
                        f"Filter operator 'between' on column '{flt.column}' requires a list of exactly two values [min, max]."
                    )
            elif flt.operator == FilterOperator.IN:
                if not isinstance(flt.value, list) or len(flt.value) == 0:
                    raise QueryValidationException(
                        f"Filter operator 'in' on column '{flt.column}' requires a non-empty list of values."
                    )
            elif flt.operator in {FilterOperator.IS_NULL, FilterOperator.IS_NOT_NULL}:
                flt.value = None

            # Type compatibility checks
            if flt.operator in ORDERED_COMPARISON_OPERATORS:
                if col_info.inferred_type not in NUMERIC_TYPES and not col_info.candidate_datetime:
                    warnings.append(
                        f"Ordered comparison '{flt.operator}' applied to non-numeric column '{flt.column}' "
                        f"(inferred type: {col_info.inferred_type})."
                    )

        # 4. Validate Aggregations
        aggregation_clauses = request.aggregations or []
        alias_names: Set[str] = set()
        for agg in aggregation_clauses:
            if agg.alias:
                cls._validate_identifier_safety(agg.alias)
                alias_names.add(agg.alias)

            if agg.column and agg.column != "*":
                cls._validate_identifier_safety(agg.column)
                if agg.column not in valid_col_names:
                    raise QueryValidationException(
                        f"Aggregation column '{agg.column}' does not exist in dataset."
                    )
                col_info = col_map[agg.column]

                if agg.function in NUMERIC_AGGREGATIONS:
                    if col_info.inferred_type not in NUMERIC_TYPES:
                        raise QueryValidationException(
                            f"Numerical aggregation '{agg.function.value}' requires a numeric column, "
                            f"but column '{agg.column}' has type '{col_info.inferred_type}'."
                        )
                elif agg.function in ORDERABLE_AGGREGATIONS:
                    if col_info.inferred_type not in NUMERIC_TYPES and not col_info.candidate_datetime:
                        raise QueryValidationException(
                            f"Aggregation '{agg.function.value}' requires a numeric or datetime column, "
                            f"but column '{agg.column}' has type '{col_info.inferred_type}'."
                        )

        # 5. Validate Time Dimension
        if request.time_dimension:
            td = request.time_dimension
            cls._validate_identifier_safety(td.column)
            if td.column not in valid_col_names:
                raise QueryValidationException(
                    f"Time dimension column '{td.column}' does not exist in dataset."
                )
            col_info = col_map[td.column]
            if col_info.inferred_type not in TEMPORAL_TYPES and not col_info.candidate_datetime:
                raise QueryValidationException(
                    f"Time dimension requires a date or datetime column, "
                    f"but column '{td.column}' has inferred type '{col_info.inferred_type}'."
                )
            alias = td.alias or f"{td.column}_{td.interval.value}"
            cls._validate_identifier_safety(alias)
            alias_names.add(alias)

        # 6. Validate Correlation
        if request.correlation:
            corr = request.correlation
            cls._validate_identifier_safety(corr.x_column)
            cls._validate_identifier_safety(corr.y_column)
            if corr.x_column not in valid_col_names:
                raise QueryValidationException(f"Correlation column '{corr.x_column}' does not exist in dataset.")
            if corr.y_column not in valid_col_names:
                raise QueryValidationException(f"Correlation column '{corr.y_column}' does not exist in dataset.")

            x_info = col_map[corr.x_column]
            y_info = col_map[corr.y_column]
            if x_info.inferred_type not in NUMERIC_TYPES:
                raise QueryValidationException(
                    f"Correlation requires numeric columns, but '{corr.x_column}' has type '{x_info.inferred_type}'."
                )
            if y_info.inferred_type not in NUMERIC_TYPES:
                raise QueryValidationException(
                    f"Correlation requires numeric columns, but '{corr.y_column}' has type '{y_info.inferred_type}'."
                )

        # 7. Validate Statistical Comparison
        if request.comparison:
            comp = request.comparison
            cls._validate_identifier_safety(comp.metric_column)
            cls._validate_identifier_safety(comp.group_column)
            if comp.metric_column not in valid_col_names:
                raise QueryValidationException(f"Comparison metric column '{comp.metric_column}' does not exist.")
            if comp.group_column not in valid_col_names:
                raise QueryValidationException(f"Comparison grouping column '{comp.group_column}' does not exist.")

            m_info = col_map[comp.metric_column]
            if m_info.inferred_type not in NUMERIC_TYPES:
                raise QueryValidationException(
                    f"Statistical comparison metric must be numeric, but '{comp.metric_column}' is '{m_info.inferred_type}'."
                )

        # 8. Validate Sort By
        sort_clauses = request.sort_by or []
        allowed_sort_targets = valid_col_names.union(alias_names)
        if request.group_ranking and request.group_ranking.rank_alias:
            allowed_sort_targets.add(request.group_ranking.rank_alias)

        for s in sort_clauses:
            cls._validate_identifier_safety(s.column)
            if s.column not in allowed_sort_targets:
                raise QueryValidationException(
                    f"Sort column '{s.column}' is not a valid dataset column or aggregation alias."
                )

        # 8b. Validate Group-Wise Ranking
        if request.group_ranking:
            gr = request.group_ranking
            cls._validate_identifier_safety(gr.order_by)
            for p_col in gr.partition_by:
                cls._validate_identifier_safety(p_col)
            if gr.rank_alias:
                cls._validate_identifier_safety(gr.rank_alias)

            # Available base columns produced prior to windowing
            if aggregation_clauses or group_by_cols or request.time_dimension:
                available_cols = set(group_by_cols)
                if request.time_dimension:
                    td_alias = request.time_dimension.alias or f"{request.time_dimension.column}_{request.time_dimension.interval.value}"
                    available_cols.add(td_alias)
                    available_cols.add(request.time_dimension.column)
                for agg in aggregation_clauses:
                    agg_alias = agg.alias or (
                        f"{agg.function.value}_{agg.column}"
                        if agg.column and agg.column != "*"
                        else f"{agg.function.value}_total"
                    )
                    available_cols.add(agg_alias)
            else:
                available_cols = set(selected_cols) if selected_cols else set(valid_col_names)

            # Check partition_by columns
            for p_col in gr.partition_by:
                if p_col not in available_cols and p_col not in valid_col_names:
                    raise QueryValidationException(
                        f"Group ranking partition_by column '{p_col}' does not exist in available query columns."
                    )

            # Check order_by column existence
            if gr.order_by not in available_cols and gr.order_by not in valid_col_names and gr.order_by not in alias_names:
                raise QueryValidationException(
                    f"Group ranking order_by column '{gr.order_by}' does not exist in available query columns."
                )

            # Check order_by numeric compatibility
            is_numeric = False
            if gr.order_by in col_map and col_map[gr.order_by].inferred_type in NUMERIC_TYPES:
                is_numeric = True
            elif aggregation_clauses:
                for agg in aggregation_clauses:
                    agg_alias = agg.alias or (
                        f"{agg.function.value}_{agg.column}"
                        if agg.column and agg.column != "*"
                        else f"{agg.function.value}_total"
                    )
                    if gr.order_by == agg_alias:
                        is_numeric = True
                        break

            if not is_numeric:
                if gr.order_by in col_map and col_map[gr.order_by].inferred_type not in NUMERIC_TYPES:
                    raise QueryValidationException(
                        f"Group ranking order_by column '{gr.order_by}' must be numeric, but has type '{col_map[gr.order_by].inferred_type}'."
                    )

            if gr.top_n < 1:
                raise QueryValidationException("Group ranking top_n must be at least 1.")
            if gr.top_n > 1000:
                raise QueryValidationException("Group ranking top_n cannot exceed 1000.")

        # 9. Validate Limits
        limit = request.limit if request.limit is not None else settings.DEFAULT_ANALYTICS_LIMIT
        if limit > settings.MAX_ANALYTICS_LIMIT:
            raise QueryValidationException(
                f"Requested limit of {limit:,} rows exceeds maximum permitted limit of {settings.MAX_ANALYTICS_LIMIT:,} rows."
            )
        offset = request.offset or 0

        # 10. Classify Operation Type
        if request.correlation:
            op_type = "correlation"
        elif request.comparison:
            op_type = "comparison"
        elif request.group_ranking:
            op_type = "group_ranking"
        elif request.time_dimension:
            op_type = "time_series"
        elif aggregation_clauses or group_by_cols:
            op_type = "aggregate"
        else:
            op_type = "filter_select"

        return PlannedQuery(
            operation_type=op_type,
            selected_columns=selected_cols,
            filters=filter_clauses,
            group_by=group_by_cols,
            aggregations=aggregation_clauses,
            time_dimension=request.time_dimension,
            correlation=request.correlation,
            comparison=request.comparison,
            group_ranking=request.group_ranking,
            sort_by=sort_clauses,
            limit=limit,
            offset=offset,
            timeout_seconds=request.timeout_seconds,
            warnings=warnings,
        )
