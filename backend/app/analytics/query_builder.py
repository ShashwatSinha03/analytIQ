"""Safe, parameterized DuckDB SQL query generation."""

from typing import Any, List, Tuple
from app.analytics.operations import AGGREGATION_SQL_MAP, TIME_INTERVAL_MAP
from app.analytics.query_planner import PlannedQuery
from app.schemas.analytics import FilterClause, FilterOperator


def quote_identifier(name: str) -> str:
    """Safely escape and double-quote SQL identifiers (table, column, alias)."""
    escaped = name.replace('"', '""')
    return f'"{escaped}"'


class QueryBuilder:
    """Constructs parameterized SQL queries from validated query plans."""

    @classmethod
    def build_sql(cls, plan: PlannedQuery) -> Tuple[str, str, List[Any], List[Any]]:
        """Build the main execution query and the total count query with parameters.

        Returns (main_sql, count_sql, main_params, count_params).
        """
        select_exprs: List[str] = []
        group_exprs: List[str] = []
        where_clauses: List[str] = []
        params: List[Any] = []

        # 1. Filters (WHERE clause)
        for flt in plan.filters:
            col_q = quote_identifier(flt.column)
            op = flt.operator

            if op == FilterOperator.IS_NULL:
                where_clauses.append(f"{col_q} IS NULL")
            elif op == FilterOperator.IS_NOT_NULL:
                where_clauses.append(f"{col_q} IS NOT NULL")
            elif op == FilterOperator.EQUALS:
                where_clauses.append(f"{col_q} = ?")
                params.append(flt.value)
            elif op == FilterOperator.NOT_EQUALS:
                where_clauses.append(f"({col_q} != ? OR {col_q} IS NULL)")
                params.append(flt.value)
            elif op == FilterOperator.GREATER_THAN:
                where_clauses.append(f"{col_q} > ?")
                params.append(flt.value)
            elif op == FilterOperator.GREATER_THAN_OR_EQUAL:
                where_clauses.append(f"{col_q} >= ?")
                params.append(flt.value)
            elif op == FilterOperator.LESS_THAN:
                where_clauses.append(f"{col_q} < ?")
                params.append(flt.value)
            elif op == FilterOperator.LESS_THAN_OR_EQUAL:
                where_clauses.append(f"{col_q} <= ?")
                params.append(flt.value)
            elif op == FilterOperator.CONTAINS:
                where_clauses.append(f"CAST({col_q} AS VARCHAR) ILIKE ?")
                params.append(f"%{flt.value}%")
            elif op == FilterOperator.STARTS_WITH:
                where_clauses.append(f"CAST({col_q} AS VARCHAR) ILIKE ?")
                params.append(f"{flt.value}%")
            elif op == FilterOperator.IN:
                placeholders = ", ".join(["?"] * len(flt.value))
                where_clauses.append(f"{col_q} IN ({placeholders})")
                params.extend(flt.value)
            elif op == FilterOperator.BETWEEN:
                where_clauses.append(f"{col_q} BETWEEN ? AND ?")
                params.extend(flt.value)

        # 2. Time Dimension
        if plan.time_dimension:
            td = plan.time_dimension
            interval_spec, strftime_format = TIME_INTERVAL_MAP[td.interval]
            col_q = quote_identifier(td.column)
            alias = td.alias or f"{td.column}_{td.interval.value}"
            alias_q = quote_identifier(alias)

            # strftime(date_trunc('month', try_cast(col AS TIMESTAMP)), '%Y-%m')
            time_expr = (
                f"strftime(date_trunc('{interval_spec}', try_cast({col_q} AS TIMESTAMP)), "
                f"'{strftime_format}') AS {alias_q}"
            )
            select_exprs.append(time_expr)
            # Add to group by
            group_exprs.append(alias_q)

        # 3. Grouping Columns
        for g_col in plan.group_by:
            g_q = quote_identifier(g_col)
            select_exprs.append(g_q)
            group_exprs.append(g_q)

        # 4. Aggregations
        for agg in plan.aggregations:
            col_name = agg.column
            func = agg.function
            if not col_name or col_name == "*":
                col_expr = "*"
                alias = agg.alias or f"{func.value}_total"
            else:
                col_expr = quote_identifier(col_name)
                alias = agg.alias or f"{func.value}_{col_name}"

            sql_template = AGGREGATION_SQL_MAP[func]
            agg_expr = f"{sql_template.format(col=col_expr)} AS {quote_identifier(alias)}"
            select_exprs.append(agg_expr)

        # 5. Selected Columns (for non-aggregate queries)
        if not plan.aggregations and not plan.group_by and not plan.time_dimension:
            if plan.selected_columns:
                select_exprs.extend([quote_identifier(col) for col in plan.selected_columns])
            else:
                select_exprs.append("*")

        # Assemble WHERE clause
        where_sql = f" WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        # Assemble GROUP BY clause
        group_sql = f" GROUP BY {', '.join(group_exprs)}" if group_exprs else ""

        # Base query string
        base_query = f"SELECT {', '.join(select_exprs)} FROM dataset_table{where_sql}{group_sql}"

        # Count query for total matched rows
        count_sql = f"SELECT COUNT(*) FROM ({base_query}) AS count_subquery"
        count_params = list(params)

        # 6. Sorting
        order_clauses = []
        if plan.sort_by:
            for s in plan.sort_by:
                s_q = quote_identifier(s.column)
                dir_str = "ASC" if s.direction.value.lower() == "asc" else "DESC"
                order_clauses.append(f"{s_q} {dir_str}")
        order_sql = f" ORDER BY {', '.join(order_clauses)}" if order_clauses else ""

        # 7. Pagination
        limit_sql = f" LIMIT ? OFFSET ?"
        main_sql = f"{base_query}{order_sql}{limit_sql}"
        main_params = list(params) + [plan.limit, plan.offset]

        return main_sql, count_sql, main_params, count_params
