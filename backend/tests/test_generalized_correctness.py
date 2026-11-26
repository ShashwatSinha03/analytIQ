"""Comprehensive independent analytical correctness test suite.

Validates query planning, SQL generation, filter semantics, null safety,
counting semantics, grouping, and pagination against ground truth.
"""

import duckdb
import pytest
from app.analytics.query_builder import QueryBuilder
from app.analytics.query_planner import PlannedQuery
from app.schemas.analytics import (
    AggregationClause,
    AggregationFunction,
    FilterClause,
    FilterOperator,
    SortClause,
    SortDirection,
)


@pytest.fixture
def synthetic_con():
    """In-memory DuckDB connection loaded with synthetic ground truth dataset."""
    con = duckdb.connect(":memory:")
    con.execute("""
        CREATE TABLE dataset_table (
            id INTEGER,
            category VARCHAR,
            amount DOUBLE,
            notes VARCHAR
        );
        INSERT INTO dataset_table VALUES
            (1, 'Electronics', 100.0, 'valid note'),
            (2, 'Electronics', 250.0, NULL),
            (3, 'Furniture', 50.0, 'discounted'),
            (4, 'Furniture', NULL, 'clearance'),
            (5, 'Clothing', 30.0, 'summer sale'),
            (6, 'Clothing', 80.0, NULL),
            (7, 'Books', 15.0, 'new arrival'),
            (8, 'Books', 45.0, 'bestseller'),
            (9, NULL, 120.0, 'no category'),
            (10, 'Furniture', 300.0, '');
    """)
    yield con
    con.close()


def make_plan(
    filters=None,
    group_by=None,
    aggregations=None,
    selected_columns=None,
    sort_by=None,
    limit=100,
    offset=0,
):
    return PlannedQuery(
        operation_type="query",
        selected_columns=selected_columns or ["id", "category", "amount", "notes"],
        filters=filters or [],
        group_by=group_by or [],
        aggregations=aggregations or [],
        time_dimension=None,
        correlation=None,
        comparison=None,
        group_ranking=None,
        sort_by=sort_by or [],
        limit=limit,
        offset=offset,
        timeout_seconds=30.0,
        warnings=[],
    )


def test_null_filter_semantics(synthetic_con):
    """Test IS NULL and IS_NOT_NULL operators."""
    # 1. IS NULL
    plan_null = make_plan(filters=[FilterClause(column="category", operator=FilterOperator.IS_NULL)])
    main_sql, count_sql, raw_count_sql, m_params, c_params, r_params = QueryBuilder.build_sql(plan_null)
    rows = synthetic_con.execute(main_sql, m_params).fetchall()
    assert len(rows) == 1
    assert rows[0][0] == 9

    # 2. IS NOT NULL
    plan_not_null = make_plan(filters=[FilterClause(column="category", operator=FilterOperator.IS_NOT_NULL)])
    main_sql, count_sql, raw_count_sql, m_params, c_params, r_params = QueryBuilder.build_sql(plan_not_null)
    cnt = synthetic_con.execute(count_sql, c_params).fetchone()[0]
    assert cnt == 9


def test_equals_null_value_safety(synthetic_con):
    """Ensure EQUALS with None value safely treats as IS NULL, and NOT_EQUALS with None treats as IS NOT NULL."""
    # EQUALS None -> IS NULL
    plan_eq_none = make_plan(filters=[FilterClause(column="notes", operator=FilterOperator.EQUALS, value=None)])
    main_sql, _, _, m_params, _, _ = QueryBuilder.build_sql(plan_eq_none)
    rows = synthetic_con.execute(main_sql, m_params).fetchall()
    # IDs 2 and 6 have NULL notes
    assert set(r[0] for r in rows) == {2, 6}

    # NOT_EQUALS None -> IS NOT NULL
    plan_neq_none = make_plan(filters=[FilterClause(column="notes", operator=FilterOperator.NOT_EQUALS, value=None)])
    main_sql, _, _, m_params, _, _ = QueryBuilder.build_sql(plan_neq_none)
    rows = synthetic_con.execute(main_sql, m_params).fetchall()
    assert len(rows) == 8


def test_not_equals_semantics_including_nulls(synthetic_con):
    """SQL != drops NULL by default. NOT_EQUALS operator must preserve NULL rows in accordance with standard intuitive semantics."""
    plan_neq = make_plan(filters=[FilterClause(column="category", operator=FilterOperator.NOT_EQUALS, value="Electronics")])
    main_sql, _, _, m_params, _, _ = QueryBuilder.build_sql(plan_neq)
    rows = synthetic_con.execute(main_sql, m_params).fetchall()
    # Total 10 rows: 2 are Electronics. Expect 8 rows (including category IS NULL).
    assert len(rows) == 8
    categories = [r[1] for r in rows]
    assert "Electronics" not in categories
    assert None in categories


def test_between_inverted_bounds(synthetic_con):
    """BETWEEN filter should safely sort bounds if provided inverted [max, min]."""
    plan = make_plan(filters=[FilterClause(column="amount", operator=FilterOperator.BETWEEN, value=[200.0, 50.0])])
    main_sql, count_sql, _, m_params, c_params, _ = QueryBuilder.build_sql(plan)
    rows = synthetic_con.execute(main_sql, m_params).fetchall()
    # Amounts between 50 and 200: 100.0 (id 1), 50.0 (id 3), 80.0 (id 6), 120.0 (id 9)
    assert set(r[0] for r in rows) == {1, 3, 6, 9}
    assert synthetic_con.execute(count_sql, c_params).fetchone()[0] == 4


def test_in_filter_with_null(synthetic_con):
    """IN filter containing None value should match both explicit values and NULL."""
    plan = make_plan(filters=[FilterClause(column="category", operator=FilterOperator.IN, value=["Books", None])])
    main_sql, _, _, m_params, _, _ = QueryBuilder.build_sql(plan)
    rows = synthetic_con.execute(main_sql, m_params).fetchall()
    # IDs 7, 8 (Books) + ID 9 (NULL)
    assert set(r[0] for r in rows) == {7, 8, 9}


def test_pagination_and_total_counts(synthetic_con):
    """Total matching rows count must reflect all matches regardless of limit/offset pagination."""
    # Filter for all non-null categories (9 rows) with limit=3, offset=3
    plan = make_plan(
        filters=[FilterClause(column="category", operator=FilterOperator.IS_NOT_NULL)],
        sort_by=[SortClause(column="id", direction=SortDirection.ASC)],
        limit=3,
        offset=3,
    )
    main_sql, count_sql, raw_count_sql, m_params, c_params, r_params = QueryBuilder.build_sql(plan)

    returned_rows = synthetic_con.execute(main_sql, m_params).fetchall()
    total_matches = synthetic_con.execute(count_sql, c_params).fetchone()[0]
    raw_matches = synthetic_con.execute(raw_count_sql, r_params).fetchone()[0]

    assert len(returned_rows) == 3
    assert total_matches == 9
    assert raw_matches == 9
    assert [r[0] for r in returned_rows] == [4, 5, 6]  # 4th, 5th, 6th rows


def test_aggregation_and_raw_record_counts(synthetic_con):
    """Grouped query should distinguish total_matching_records (raw matching records) from total_rows (number of groups)."""
    # Group by category, calculating SUM(amount)
    plan = make_plan(
        filters=[FilterClause(column="category", operator=FilterOperator.IS_NOT_NULL)],
        group_by=["category"],
        aggregations=[AggregationClause(column="amount", function=AggregationFunction.SUM, alias="sum_amount")],
        limit=2,
    )
    main_sql, count_sql, raw_count_sql, m_params, c_params, r_params = QueryBuilder.build_sql(plan)

    returned_rows = synthetic_con.execute(main_sql, m_params).fetchall()
    group_count = synthetic_con.execute(count_sql, c_params).fetchone()[0]
    raw_record_count = synthetic_con.execute(raw_count_sql, r_params).fetchone()[0]

    # There are 4 distinct categories: Electronics, Furniture, Clothing, Books
    assert group_count == 4
    # Returned rows is truncated to page limit 2
    assert len(returned_rows) == 2
    # But underlying records matching IS_NOT_NULL is 9
    assert raw_record_count == 9
