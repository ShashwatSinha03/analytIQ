"""Mapping and validation rules for analytical operations, functions, and filters."""

from typing import Set
from app.schemas.analytics import AggregationFunction, FilterOperator, TimeInterval

# Numeric analytical types allowed for mathematical operations
NUMERIC_TYPES: Set[str] = {"numeric"}

# Types permitted for temporal operations
TEMPORAL_TYPES: Set[str] = {"datetime"}

# Aggregations strictly requiring numeric columns
NUMERIC_AGGREGATIONS: Set[AggregationFunction] = {
    AggregationFunction.SUM,
    AggregationFunction.AVERAGE,
    AggregationFunction.MEDIAN,
    AggregationFunction.STANDARD_DEVIATION,
    AggregationFunction.VARIANCE,
}

# Aggregations supporting orderable types (numeric, datetime)
ORDERABLE_AGGREGATIONS: Set[AggregationFunction] = {
    AggregationFunction.MINIMUM,
    AggregationFunction.MAXIMUM,
}

# Filter operators requiring numeric or temporal types
ORDERED_COMPARISON_OPERATORS: Set[FilterOperator] = {
    FilterOperator.GREATER_THAN,
    FilterOperator.GREATER_THAN_OR_EQUAL,
    FilterOperator.LESS_THAN,
    FilterOperator.LESS_THAN_OR_EQUAL,
    FilterOperator.BETWEEN,
}

# String pattern operators
STRING_OPERATORS: Set[FilterOperator] = {
    FilterOperator.CONTAINS,
    FilterOperator.STARTS_WITH,
}

# Map aggregation function to DuckDB SQL expression template
AGGREGATION_SQL_MAP = {
    AggregationFunction.COUNT: "COUNT({col})",
    AggregationFunction.COUNT_DISTINCT: "COUNT(DISTINCT {col})",
    AggregationFunction.SUM: "SUM({col})",
    AggregationFunction.AVERAGE: "AVG({col})",
    AggregationFunction.MEDIAN: "MEDIAN({col})",
    AggregationFunction.MINIMUM: "MIN({col})",
    AggregationFunction.MAXIMUM: "MAX({col})",
    AggregationFunction.STANDARD_DEVIATION: "STDDEV_SAMP({col})",
    AggregationFunction.VARIANCE: "VAR_SAMP({col})",
}

# Map time interval to DuckDB date_trunc interval specifier and strftime format
TIME_INTERVAL_MAP = {
    TimeInterval.DAILY: ("day", "%Y-%m-%d"),
    TimeInterval.WEEKLY: ("week", "%Y-W%W"),
    TimeInterval.MONTHLY: ("month", "%Y-%m"),
    TimeInterval.QUARTERLY: ("quarter", "%Y-Q"),
    TimeInterval.YEARLY: ("year", "%Y"),
}
