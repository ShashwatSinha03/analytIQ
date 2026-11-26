"""Safe, parameterized DuckDB SQL query generation."""

from typing import Any, List, Tuple
from app.analytics.operations import AGGREGATION_SQL_MAP, TIME_INTERVAL_MAP
from app.analytics.query_planner import PlannedQuery
from app.schemas.analytics import FilterClause, FilterOperator, RankingMethod, TimeInterval


def quote_identifier(name: str) -> str:
    """Safely escape and double-quote SQL identifiers (table, column, alias)."""
    escaped = name.replace('"', '""')
    return f'"{escaped}"'


class QueryBuilder:
    """Constructs parameterized SQL queries from validated query plans."""

    @classmethod
    def build_sql(cls, plan: PlannedQuery) -> Tuple[str, str, str, List[Any], List[Any], List[Any]]:
        """Build the main execution query, the total result count query, and raw matching rows count query.

        Returns (main_sql, count_sql, raw_count_sql, main_params, count_params, raw_count_params).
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
                if flt.value is None:
                    where_clauses.append(f"{col_q} IS NULL")
                else:
                    where_clauses.append(f"{col_q} = ?")
                    params.append(flt.value)
            elif op == FilterOperator.NOT_EQUALS:
                if flt.value is None:
                    where_clauses.append(f"{col_q} IS NOT NULL")
                else:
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
                # Handle nulls inside IN list safely
                non_null_vals = [v for v in flt.value if v is not None]
                has_null = len(non_null_vals) < len(flt.value)

                sub_clauses = []
                if non_null_vals:
                    placeholders = ", ".join(["?"] * len(non_null_vals))
                    sub_clauses.append(f"{col_q} IN ({placeholders})")
                    params.extend(non_null_vals)
                if has_null:
                    sub_clauses.append(f"{col_q} IS NULL")

                if sub_clauses:
                    if len(sub_clauses) == 1:
                        where_clauses.append(sub_clauses[0])
                    else:
                        where_clauses.append(f"({' OR '.join(sub_clauses)})")
                else:
                    where_clauses.append("1 = 0")
            elif op == FilterOperator.BETWEEN:
                val1, val2 = flt.value[0], flt.value[1]
                # Ensure boundary order min <= max
                try:
                    if val1 is not None and val2 is not None and val1 > val2:
                        val1, val2 = val2, val1
                except TypeError:
                    pass
                where_clauses.append(f"{col_q} BETWEEN ? AND ?")
                params.extend([val1, val2])

        # 2. Time Dimension
        if plan.time_dimension:
            td = plan.time_dimension
            col_q = quote_identifier(td.column)
            alias = td.alias or f"{td.column}_{td.interval.value}"
            alias_q = quote_identifier(alias)

            if td.interval == TimeInterval.QUARTERLY:
                time_expr = (
                    f"CASE WHEN try_cast({col_q} AS TIMESTAMP) IS NULL THEN NULL "
                    f"ELSE strftime(date_trunc('quarter', try_cast({col_q} AS TIMESTAMP)), '%Y') || '-Q' || "
                    f"quarter(try_cast({col_q} AS TIMESTAMP)) END AS {alias_q}"
                )
            else:
                interval_spec, strftime_format = TIME_INTERVAL_MAP[td.interval]
                time_expr = (
                    f"CASE WHEN try_cast({col_q} AS TIMESTAMP) IS NULL THEN NULL "
                    f"ELSE strftime(date_trunc('{interval_spec}', try_cast({col_q} AS TIMESTAMP)), "
                    f"'{strftime_format}') END AS {alias_q}"
                )
            select_exprs.append(time_expr)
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

        # 6. Sorting Expressions
        order_clauses = []
        if plan.sort_by:
            for s in plan.sort_by:
                s_q = quote_identifier(s.column)
                dir_str = "ASC" if s.direction.value.lower() == "asc" else "DESC"
                order_clauses.append(f"{s_q} {dir_str}")

        # Raw matching records count query (rows matching WHERE filters on dataset_table before grouping/aggregating)
        raw_count_sql = f"SELECT COUNT(*) FROM dataset_table{where_sql}"
        raw_count_params = list(params)

        # 7. Check if Group-Wise Window Ranking is Requested
        if plan.group_ranking:
            gr = plan.group_ranking
            partition_by_sql = ", ".join([quote_identifier(c) for c in gr.partition_by])
            order_by_sql = quote_identifier(gr.order_by)
            order_dir = "ASC" if gr.direction.value.lower() == "asc" else "DESC"

            if gr.ranking_method == RankingMethod.ROW_NUMBER:
                rank_func = "ROW_NUMBER"
            elif gr.ranking_method == RankingMethod.RANK:
                rank_func = "RANK"
            else:
                rank_func = "DENSE_RANK"

            rank_alias = gr.rank_alias or "rank"
            rank_col_q = quote_identifier(rank_alias)

            ranked_cte = (
                f"WITH base_query AS (\n"
                f"    {base_query}\n"
                f"),\n"
                f"ranked_query AS (\n"
                f"    SELECT *,\n"
                f"           {rank_func}() OVER (\n"
                f"               PARTITION BY {partition_by_sql}\n"
                f"               ORDER BY {order_by_sql} {order_dir}\n"
                f"           ) AS {rank_col_q}\n"
                f"    FROM base_query\n"
                f")"
            )

            select_final = "*" if gr.include_rank_column else f"* EXCLUDE ({rank_col_q})"

            count_sql = (
                f"{ranked_cte}\n"
                f"SELECT COUNT(*) FROM ranked_query WHERE {rank_col_q} <= ?"
            )
            count_params = list(params) + [gr.top_n]

            if order_clauses:
                ranking_order_sql = f" ORDER BY {', '.join(order_clauses)}"
            else:
                partition_order = ", ".join([f"{quote_identifier(c)} ASC" for c in gr.partition_by])
                ranking_order_sql = f" ORDER BY {partition_order}, {rank_col_q} ASC"

            main_sql = (
                f"{ranked_cte}\n"
                f"SELECT {select_final}\n"
                f"FROM ranked_query\n"
                f"WHERE {rank_col_q} <= ?\n"
                f"{ranking_order_sql}\n"
                f"LIMIT ? OFFSET ?"
            )
            main_params = list(params) + [gr.top_n, plan.limit, plan.offset]
            return main_sql, count_sql, raw_count_sql, main_params, count_params, raw_count_params

        # Standard non-windowed queries
        count_sql = f"SELECT COUNT(*) FROM ({base_query}) AS count_subquery"
        count_params = list(params)

        order_sql = f" ORDER BY {', '.join(order_clauses)}" if order_clauses else ""
        limit_sql = f" LIMIT ? OFFSET ?"
        main_sql = f"{base_query}{order_sql}{limit_sql}"
        main_params = list(params) + [plan.limit, plan.offset]

        return main_sql, count_sql, raw_count_sql, main_params, count_params, raw_count_params
