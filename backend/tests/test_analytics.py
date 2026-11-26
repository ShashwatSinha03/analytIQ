"""Comprehensive unit and API tests for the deterministic analytical engine."""

import io
import pandas as pd
import pytest
from fastapi import status
from fastapi.testclient import TestClient
from app.schemas.analytics import (
    AggregationFunction,
    CorrelationMethod,
    FilterOperator,
    SortDirection,
    TimeInterval,
)


@pytest.fixture
def ranking_dataset(client: TestClient) -> str:
    """Upload a dataset with groups and ties for group-wise ranking tests."""
    csv_content = io.BytesIO(
        b"dept,emp,salary,performance\n"
        b"Sales,Alice,100000,90\n"
        b"Sales,Bob,100000,85\n"
        b"Sales,Charlie,90000,80\n"
        b"Sales,Dave,80000,75\n"
        b"Engineering,Eve,200000,98\n"
        b"Engineering,Frank,190000,95\n"
        b"Engineering,Grace,190000,95\n"
        b"Engineering,Hank,150000,80\n"
        b"HR,Iris,85000,90\n"
        b"HR,Jack,70000,80\n"
    )
    res = client.post("/api/v1/datasets/upload", files={"file": ("ranking_test.csv", csv_content, "text/csv")})
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


@pytest.fixture
def monthly_sales_dataset(client: TestClient) -> str:
    """Upload monthly multi-category sales for top-N ranking tests."""
    csv_content = io.BytesIO(
        b"order_date,category,revenue\n"
        b"2026-01-05,Electronics,10000\n"
        b"2026-01-10,Books,2000\n"
        b"2026-01-15,Clothing,5000\n"
        b"2026-01-20,Home,1500\n"
        b"2026-02-02,Electronics,12000\n"
        b"2026-02-14,Clothing,8000\n"
        b"2026-02-20,Books,4000\n"
        b"2026-02-25,Toys,3000\n"
    )
    res = client.post("/api/v1/datasets/upload", files={"file": ("monthly_sales.csv", csv_content, "text/csv")})
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


@pytest.fixture
def temporal_dataset(client: TestClient) -> str:
    """Upload dataset covering all time intervals, boundaries, leap years, and invalid dates."""
    csv_content = io.BytesIO(
        b"event_id,event_date,amount\n"
        b"1,2024-02-29,100.0\n"
        b"2,2025-12-31,200.0\n"
        b"3,2026-01-01,300.0\n"
        b"4,2026-03-31,400.0\n"
        b"5,2026-04-01,500.0\n"
        b"6,2026-11-23,600.0\n"
        b"7,invalid-date,700.0\n"
        b"8,,800.0\n"
    )
    res = client.post("/api/v1/datasets/upload", files={"file": ("temporal_test.csv", csv_content, "text/csv")})
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


@pytest.fixture
def sales_dataset(client: TestClient) -> str:
    """Upload a rich sales test dataset for analytical querying."""
    csv_content = io.BytesIO(
        b"order_id,customer_name,country,category,amount,quantity,discount,order_date,notes\n"
        b"1,Alice,India,Electronics,100.0,2,0.1,2023-01-15,first order\n"
        b"2,Bob,USA,Furniture,200.0,1,0.0,2023-01-20,standard\n"
        b"3,Charlie,India,Electronics,300.0,3,0.15,2023-02-10,bulk\n"
        b"4,David,UK,Furniture,400.0,2,0.05,2023-02-25,\n"
        b"5,Eve,India,Clothing,50.0,5,0.2,2023-03-05,spring sale\n"
        b"6,Frank,USA,Clothing,70.0,2,0.0,2023-03-18,\n"
        b"7,Grace,India,Electronics,500.0,4,0.25,2023-04-12,vip client\n"
        b"8,Heidi,UK,Electronics,150.0,1,0.0,2023-05-22,regular\n"
    )
    res = client.post("/api/v1/datasets/upload", files={"file": ("sales_test.csv", csv_content, "text/csv")})
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


@pytest.fixture
def excel_dataset(client: TestClient) -> str:
    """Upload an Excel (.xlsx) dataset for cross-format analytical verification."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df = pd.DataFrame({
            "product_id": [101, 102, 103, 104],
            "dept": ["Tech", "Home", "Tech", "Home"],
            "revenue": [1200.0, 850.0, 2400.0, 950.0],
            "units": [12, 10, 24, 8],
        })
        df.to_excel(writer, sheet_name="Products", index=False)
    buffer.seek(0)

    res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("inventory.xlsx", buffer, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert res.status_code == status.HTTP_201_CREATED
    return res.json()["metadata"]["dataset_id"]


# ==============================================================================
# 1. Schema and Preview Endpoints
# ==============================================================================

def test_get_dataset_schema(client: TestClient, sales_dataset: str) -> None:
    """Verify retrieval of dataset schema and type classifications."""
    res = client.get(f"/api/v1/datasets/{sales_dataset}/schema")
    assert res.status_code == status.HTTP_200_OK

    data = res.json()
    assert data["dataset_id"] == sales_dataset
    assert data["row_count"] == 8
    assert data["column_count"] == 9

    col_names = [c["name"] for c in data["columns"]]
    assert "amount" in col_names
    assert "order_date" in col_names

    amount_col = next(c for c in data["columns"] if c["name"] == "amount")
    assert amount_col["inferred_type"] == "numeric"

    date_col = next(c for c in data["columns"] if c["name"] == "order_date")
    assert date_col["candidate_datetime"] is True


def test_get_dataset_preview(client: TestClient, sales_dataset: str) -> None:
    """Verify paginated dataset preview rows."""
    res = client.get(f"/api/v1/datasets/{sales_dataset}/preview?limit=3&offset=0")
    assert res.status_code == status.HTTP_200_OK

    data = res.json()
    assert data["limit"] == 3
    assert data["offset"] == 0
    assert len(data["rows"]) == 3
    assert data["total_rows"] == 8
    assert "customer_name" in data["rows"][0]


# ==============================================================================
# 2. Filtering and Selection
# ==============================================================================

def test_filter_and_select_columns(client: TestClient, sales_dataset: str) -> None:
    """Verify filtering (country = India AND amount >= 100) and column projection."""
    payload = {
        "columns": ["order_id", "customer_name", "amount", "country"],
        "filters": [
            {"column": "country", "operator": "equals", "value": "India"},
            {"column": "amount", "operator": "greater_than_or_equal", "value": 100.0},
        ],
        "sort_by": [{"column": "amount", "direction": "asc"}],
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK

    data = res.json()
    assert data["operation_type"] == "filter_select"
    assert data["result_columns"] == ["order_id", "customer_name", "amount", "country"]
    # Matching rows: Alice (100), Charlie (300), Grace (500) -> 3 rows (Eve has 50.0 so excluded)
    assert data["total_rows"] == 3
    assert data["returned_rows"] == 3
    assert [r["amount"] for r in data["result_rows"]] == [100.0, 300.0, 500.0]
    assert data["execution_duration_ms"] > 0


def test_filter_operators_suite(client: TestClient, sales_dataset: str) -> None:
    """Verify between, in, starts_with, contains, and null filter operators."""
    # 1. Between
    res_between = client.post(
        f"/api/v1/datasets/{sales_dataset}/analyze",
        json={"filters": [{"column": "amount", "operator": "between", "value": [100.0, 300.0]}]},
    )
    assert res_between.status_code == status.HTTP_200_OK
    # Amounts 100, 200, 300, 150 -> 4 rows
    assert res_between.json()["total_rows"] == 4

    # 2. In
    res_in = client.post(
        f"/api/v1/datasets/{sales_dataset}/analyze",
        json={"filters": [{"column": "country", "operator": "in", "value": ["USA", "UK"]}]},
    )
    assert res_in.status_code == status.HTTP_200_OK
    # Bob (USA), David (UK), Frank (USA), Heidi (UK) -> 4 rows
    assert res_in.json()["total_rows"] == 4

    # 3. Starts with & Contains
    res_str = client.post(
        f"/api/v1/datasets/{sales_dataset}/analyze",
        json={"filters": [{"column": "customer_name", "operator": "starts_with", "value": "A"}]},
    )
    assert res_str.json()["total_rows"] == 1
    assert res_str.json()["result_rows"][0]["customer_name"] == "Alice"

    # 4. Null & Not Null
    res_null = client.post(
        f"/api/v1/datasets/{sales_dataset}/analyze",
        json={"filters": [{"column": "notes", "operator": "is_null"}]},
    )
    assert res_null.status_code == status.HTTP_200_OK
    assert res_null.json()["total_rows"] == 2  # David and Frank have null notes


# ==============================================================================
# 3. Aggregations (Independently Verified Calculations)
# ==============================================================================

def test_full_aggregations(client: TestClient, sales_dataset: str) -> None:
    """Verify count, sum, average, median, min, max, std, var calculations against manual reference.

    Amounts: [100.0, 200.0, 300.0, 400.0, 50.0, 70.0, 500.0, 150.0]
    Count: 8
    Sum: 1770.0
    Average: 1770 / 8 = 221.25
    Sorted: [50, 70, 100, 150, 200, 300, 400, 500] -> Median = (150 + 200) / 2 = 175.0
    Min: 50.0, Max: 500.0
    Sample Variance (ddof=1): 25869.6429
    Sample Std (ddof=1): sqrt(25869.6429) = 160.8404
    Distinct Categories: Electronics, Furniture, Clothing -> 3
    """
    payload = {
        "aggregations": [
            {"column": "*", "function": "count", "alias": "total_orders"},
            {"column": "amount", "function": "sum", "alias": "total_revenue"},
            {"column": "amount", "function": "average", "alias": "avg_revenue"},
            {"column": "amount", "function": "median", "alias": "median_revenue"},
            {"column": "amount", "function": "minimum", "alias": "min_revenue"},
            {"column": "amount", "function": "maximum", "alias": "max_revenue"},
            {"column": "amount", "function": "standard_deviation", "alias": "std_revenue"},
            {"column": "amount", "function": "variance", "alias": "var_revenue"},
            {"column": "category", "function": "count_distinct", "alias": "distinct_categories"},
        ]
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK

    row = res.json()["result_rows"][0]
    assert row["total_orders"] == 8
    assert row["total_revenue"] == 1770.0
    assert row["avg_revenue"] == 221.25
    assert row["median_revenue"] == 175.0
    assert row["min_revenue"] == 50.0
    assert row["max_revenue"] == 500.0
    assert row["std_revenue"] == pytest.approx(164.0068, rel=1e-3)
    assert row["var_revenue"] == pytest.approx(26898.2143, rel=1e-3)
    assert row["distinct_categories"] == 3


# ==============================================================================
# 4. Grouping & Multiple Dimensions
# ==============================================================================

def test_grouping_by_category(client: TestClient, sales_dataset: str) -> None:
    """Verify group by category with sum(amount) and count(*).

    Expected:
    - Clothing: 50 + 70 = 120.0, count = 2
    - Electronics: 100 + 300 + 500 + 150 = 1050.0, count = 4
    - Furniture: 200 + 400 = 600.0, count = 2
    """
    payload = {
        "group_by": ["category"],
        "aggregations": [
            {"column": "*", "function": "count", "alias": "order_count"},
            {"column": "amount", "function": "sum", "alias": "category_revenue"},
        ],
        "sort_by": [{"column": "category_revenue", "direction": "desc"}],
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK

    rows = res.json()["result_rows"]
    assert len(rows) == 3
    assert rows[0]["category"] == "Electronics"
    assert rows[0]["category_revenue"] == 1050.0
    assert rows[0]["order_count"] == 4

    assert rows[1]["category"] == "Furniture"
    assert rows[1]["category_revenue"] == 600.0
    assert rows[1]["order_count"] == 2

    assert rows[2]["category"] == "Clothing"
    assert rows[2]["category_revenue"] == 120.0
    assert rows[2]["order_count"] == 2


def test_multiple_group_by_columns(client: TestClient, sales_dataset: str) -> None:
    """Verify grouping by multiple dimensions: country and category."""
    payload = {
        "group_by": ["country", "category"],
        "aggregations": [{"column": "amount", "function": "sum", "alias": "sum_amount"}],
        "sort_by": [{"column": "country", "direction": "asc"}, {"column": "category", "direction": "asc"}],
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["total_rows"] >= 5


# ==============================================================================
# 5. Time-Based Analysis
# ==============================================================================

def test_time_based_monthly_aggregation(client: TestClient, sales_dataset: str) -> None:
    """Verify monthly aggregation on order_date.

    Dates:
    - 2023-01: Alice (100) + Bob (200) = 300.0
    - 2023-02: Charlie (300) + David (400) = 700.0
    - 2023-03: Eve (50) + Frank (70) = 120.0
    - 2023-04: Grace (500) = 500.0
    - 2023-05: Heidi (150) = 150.0
    """
    payload = {
        "time_dimension": {
            "column": "order_date",
            "interval": "monthly",
            "alias": "order_month",
        },
        "aggregations": [
            {"column": "amount", "function": "sum", "alias": "monthly_revenue"},
            {"column": "*", "function": "count", "alias": "monthly_count"},
        ],
        "sort_by": [{"column": "order_month", "direction": "asc"}],
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK

    data = res.json()
    assert data["operation_type"] == "time_series"
    rows = data["result_rows"]
    assert len(rows) == 5
    assert rows[0]["order_month"] == "2023-01"
    assert rows[0]["monthly_revenue"] == 300.0
    assert rows[0]["monthly_count"] == 2

    assert rows[1]["order_month"] == "2023-02"
    assert rows[1]["monthly_revenue"] == 700.0


# ==============================================================================
# 6. Statistical Analysis (Correlation, Covariance, Comparison)
# ==============================================================================

def test_pearson_correlation(client: TestClient, sales_dataset: str) -> None:
    """Verify Pearson correlation calculation between amount and quantity.

    amounts = [100, 200, 300, 400, 50, 70, 500, 150]
    quantities = [2, 1, 3, 2, 5, 2, 4, 1]
    """
    payload = {
        "correlation": {
            "x_column": "amount",
            "y_column": "quantity",
            "method": "pearson",
        }
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK

    data = res.json()
    assert data["operation_type"] == "correlation"
    stat = data["statistics"]
    assert stat is not None
    assert stat["analysis_type"] == "correlation"
    assert stat["method"] == "pearson"
    assert stat["sample_size"] == 8
    assert isinstance(stat["coefficient"], float)
    assert "Correlation reflects statistical association only and does not establish causation" in stat["interpretation"]


def test_spearman_correlation(client: TestClient, sales_dataset: str) -> None:
    """Verify Spearman rank correlation."""
    payload = {
        "correlation": {
            "x_column": "amount",
            "y_column": "discount",
            "method": "spearman",
        }
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["statistics"]["method"] == "spearman"
    assert res.json()["statistics"]["sample_size"] == 8


def test_covariance(client: TestClient, sales_dataset: str) -> None:
    """Verify sample covariance calculation."""
    payload = {
        "correlation": {
            "x_column": "amount",
            "y_column": "amount",  # Covariance with self = variance (25869.6429)
            "method": "covariance",
        }
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["statistics"]["coefficient"] == pytest.approx(26898.2143, rel=1e-3)


def test_group_comparison(client: TestClient, sales_dataset: str) -> None:
    """Verify group-level statistical comparison of amount across countries."""
    payload = {
        "comparison": {
            "metric_column": "amount",
            "group_column": "country",
        }
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK

    data = res.json()
    assert data["operation_type"] == "comparison"
    stat = data["statistics"]
    assert stat["sample_size"] == 8
    assert "Descriptive statistical comparison" in stat["interpretation"]

    rows = data["result_rows"]
    # Countries: India (4), UK (2), USA (2)
    india = next(r for r in rows if r["group_value"] == "India")
    assert india["count"] == 4
    # India amounts: 100, 300, 50, 500 -> sum 950 / 4 = 237.5
    assert india["mean"] == 237.5


# ==============================================================================
# 7. Excel Dataset Analytics Compatibility
# ==============================================================================

def test_query_excel_dataset(client: TestClient, excel_dataset: str) -> None:
    """Verify analytical execution works seamlessly against uploaded Excel (.xlsx) files."""
    payload = {
        "group_by": ["dept"],
        "aggregations": [
            {"column": "revenue", "function": "sum", "alias": "dept_revenue"},
            {"column": "units", "function": "average", "alias": "avg_units"},
        ],
        "sort_by": [{"column": "dept_revenue", "direction": "desc"}],
    }

    res = client.post(f"/api/v1/datasets/{excel_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK

    rows = res.json()["result_rows"]
    assert len(rows) == 2
    # Tech: 1200 + 2400 = 3600.0, avg units = (12 + 24)/2 = 18.0
    assert rows[0]["dept"] == "Tech"
    assert rows[0]["dept_revenue"] == 3600.0
    assert rows[0]["avg_units"] == 18.0


# ==============================================================================
# 8. Validation and SQL Injection Defense
# ==============================================================================

def test_reject_sql_injection_in_column_name(client: TestClient, sales_dataset: str) -> None:
    """Ensure malicious SQL injection attempts in column names are rejected at the planner layer."""
    payload = {
        "columns": ["amount; DROP TABLE dataset_table; --"],
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert res.json()["error"]["code"] == "QUERY_VALIDATION_ERROR"


def test_sql_injection_in_filter_value_is_safely_parameterized(client: TestClient, sales_dataset: str) -> None:
    """Ensure SQL injection strings in filter values are parameterized and treated as literal values."""
    payload = {
        "filters": [
            {"column": "customer_name", "operator": "equals", "value": "' OR '1'='1"}
        ]
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK
    # No customer has the literal name "' OR '1'='1", so total_rows must be 0
    assert res.json()["total_rows"] == 0
    assert len(res.json()["result_rows"]) == 0


def test_reject_incompatible_aggregation(client: TestClient, sales_dataset: str) -> None:
    """Reject numerical aggregation on string/categorical column."""
    payload = {
        "aggregations": [
            {"column": "customer_name", "function": "sum", "alias": "bad_sum"}
        ]
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "requires a numeric column" in res.json()["error"]["message"]


def test_reject_time_dimension_on_non_date(client: TestClient, sales_dataset: str) -> None:
    """Reject time dimension aggregation on non-date column."""
    payload = {
        "time_dimension": {
            "column": "amount",
            "interval": "monthly",
        }
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "requires a date or datetime column" in res.json()["error"]["message"]


def test_reject_excessive_limit(client: TestClient, sales_dataset: str) -> None:
    """Reject limit values exceeding MAX_ANALYTICS_LIMIT (10,000)."""
    payload = {
        "limit": 50000,
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "exceeds maximum permitted limit" in res.json()["error"]["message"]


def test_empty_result_set(client: TestClient, sales_dataset: str) -> None:
    """Verify that a valid query returning zero records formats cleanly with empty rows."""
    payload = {
        "filters": [{"column": "country", "operator": "equals", "value": "NonExistentCountry"}]
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["total_rows"] == 0
    assert res.json()["returned_rows"] == 0
    assert res.json()["result_rows"] == []


# ==============================================================================
# Sprint 2 Closure: Timeout, Group Ranking, Concurrency & Time-Series Tests
# ==============================================================================

def test_query_execution_timeout_interrupts_safely(
    client: TestClient, sales_dataset: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that query execution timeout triggers connection.interrupt() and returns HTTP 504."""
    from app.analytics.query_builder import QueryBuilder

    # Simulate a compute-heavy query that exceeds the timeout threshold
    monkeypatch.setattr(
        QueryBuilder,
        "build_sql",
        classmethod(
            lambda cls, plan: (
                "SELECT count(*) FROM range(100000000) t1, range(100000000) t2",
                "SELECT 1",
                "SELECT 1",
                [],
                [],
                [],
            )
        ),
    )

    payload = {
        "columns": ["order_id", "customer_name", "amount"],
        "timeout_seconds": 0.05,  # 50ms timeout forces interrupt on Cartesian join
    }

    res = client.post(f"/api/v1/datasets/{sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_504_GATEWAY_TIMEOUT
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "QUERY_TIMEOUT"
    assert "timed out" in body["error"]["message"]


def test_timed_out_query_does_not_corrupt_subsequent_request(
    client: TestClient, sales_dataset: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that a timed-out query releases resources and doesn't pollute subsequent requests."""
    from app.analytics.query_builder import QueryBuilder

    # 1. Trigger timeout using mock slow query
    monkeypatch.setattr(
        QueryBuilder,
        "build_sql",
        classmethod(
            lambda cls, plan: (
                "SELECT count(*) FROM range(100000000) t1, range(100000000) t2",
                "SELECT 1",
                "SELECT 1",
                [],
                [],
                [],
            )
        ),
    )
    res_timeout = client.post(
        f"/api/v1/datasets/{sales_dataset}/analyze",
        json={"columns": ["order_id"], "timeout_seconds": 0.05},
    )
    assert res_timeout.status_code == status.HTTP_504_GATEWAY_TIMEOUT

    # 2. Undo monkeypatch and verify immediate subsequent request succeeds normally
    monkeypatch.undo()
    res_normal = client.post(
        f"/api/v1/datasets/{sales_dataset}/analyze",
        json={"columns": ["order_id", "amount"], "timeout_seconds": 30.0},
    )
    assert res_normal.status_code == status.HTTP_200_OK
    assert len(res_normal.json()["result_rows"]) == 8


def test_group_ranking_raw_rows_with_ties(client: TestClient, ranking_dataset: str) -> None:
    """Verify group-wise top-N ranking on raw records with dense_rank tie handling."""
    payload = {
        "columns": ["dept", "emp", "salary"],
        "group_ranking": {
            "partition_by": ["dept"],
            "order_by": "salary",
            "direction": "desc",
            "top_n": 2,
            "ranking_method": "dense_rank",
        },
    }

    res = client.post(f"/api/v1/datasets/{ranking_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK
    body = res.json()
    rows = body["result_rows"]

    # Verify Engineering top 2 ranks: Eve (200k, rank 1), Frank & Grace (190k, rank 2)
    eng_rows = [r for r in rows if r["dept"] == "Engineering"]
    assert len(eng_rows) == 3
    assert eng_rows[0]["emp"] == "Eve"
    assert eng_rows[0]["rank"] == 1
    assert eng_rows[1]["rank"] == 2
    assert eng_rows[2]["rank"] == 2

    # Verify Sales top 2 ranks: Alice & Bob (100k, rank 1), Charlie (90k, rank 2)
    sales_rows = [r for r in rows if r["dept"] == "Sales"]
    assert len(sales_rows) == 3
    assert sales_rows[0]["rank"] == 1
    assert sales_rows[1]["rank"] == 1
    assert sales_rows[2]["emp"] == "Charlie"
    assert sales_rows[2]["rank"] == 2

    # Verify HR: Iris (85k, rank 1), Jack (70k, rank 2)
    hr_rows = [r for r in rows if r["dept"] == "HR"]
    assert len(hr_rows) == 2
    assert hr_rows[0]["emp"] == "Iris"
    assert hr_rows[0]["rank"] == 1
    assert hr_rows[1]["emp"] == "Jack"
    assert hr_rows[1]["rank"] == 2


def test_group_ranking_monthly_aggregated_top_n(
    client: TestClient, monthly_sales_dataset: str
) -> None:
    """Verify 'Find the top two product categories by revenue for each month'."""
    payload = {
        "time_dimension": {
            "column": "order_date",
            "interval": "monthly",
            "alias": "month",
        },
        "group_by": ["category"],
        "aggregations": [
            {"column": "revenue", "function": "sum", "alias": "total_revenue"}
        ],
        "group_ranking": {
            "partition_by": ["month"],
            "order_by": "total_revenue",
            "direction": "desc",
            "top_n": 2,
            "ranking_method": "dense_rank",
        },
    }

    res = client.post(f"/api/v1/datasets/{monthly_sales_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK
    body = res.json()
    rows = body["result_rows"]

    # Month 2026-01 top 2: Electronics (10000), Clothing (5000)
    jan_rows = [r for r in rows if r["month"] == "2026-01"]
    assert len(jan_rows) == 2
    assert jan_rows[0]["category"] == "Electronics"
    assert jan_rows[0]["total_revenue"] == 10000.0
    assert jan_rows[0]["rank"] == 1
    assert jan_rows[1]["category"] == "Clothing"
    assert jan_rows[1]["total_revenue"] == 5000.0
    assert jan_rows[1]["rank"] == 2

    # Month 2026-02 top 2: Electronics (12000), Clothing (8000)
    feb_rows = [r for r in rows if r["month"] == "2026-02"]
    assert len(feb_rows) == 2
    assert feb_rows[0]["category"] == "Electronics"
    assert feb_rows[0]["total_revenue"] == 12000.0
    assert feb_rows[0]["rank"] == 1
    assert feb_rows[1]["category"] == "Clothing"
    assert feb_rows[1]["total_revenue"] == 8000.0
    assert feb_rows[1]["rank"] == 2


def test_group_ranking_tie_handling_modes(client: TestClient, ranking_dataset: str) -> None:
    """Compare dense_rank, rank, and row_number on tied records."""
    # 1. rank: ties have gaps (ranks: 1, 1, 3)
    res_rank = client.post(
        f"/api/v1/datasets/{ranking_dataset}/analyze",
        json={
            "filters": [{"column": "dept", "operator": "equals", "value": "Sales"}],
            "columns": ["dept", "emp", "salary"],
            "group_ranking": {
                "partition_by": ["dept"],
                "order_by": "salary",
                "direction": "desc",
                "top_n": 2,
                "ranking_method": "rank",
            },
        },
    )
    assert res_rank.status_code == status.HTTP_200_OK
    # In Sales: Alice & Bob are rank 1, Charlie is rank 3 (so top_n=2 only returns Alice and Bob)
    sales_rank = res_rank.json()["result_rows"]
    assert len(sales_rank) == 2
    assert sales_rank[0]["rank"] == 1
    assert sales_rank[1]["rank"] == 1

    # 2. row_number: strictly unique sequence (1, 2)
    res_row_num = client.post(
        f"/api/v1/datasets/{ranking_dataset}/analyze",
        json={
            "filters": [{"column": "dept", "operator": "equals", "value": "Sales"}],
            "columns": ["dept", "emp", "salary"],
            "group_ranking": {
                "partition_by": ["dept"],
                "order_by": "salary",
                "direction": "desc",
                "top_n": 2,
                "ranking_method": "row_number",
            },
        },
    )
    assert res_row_num.status_code == status.HTTP_200_OK
    sales_rn = res_row_num.json()["result_rows"]
    assert len(sales_rn) == 2
    assert sales_rn[0]["rank"] == 1
    assert sales_rn[1]["rank"] == 2


def test_group_ranking_ascending_and_exclude_rank(client: TestClient, ranking_dataset: str) -> None:
    """Verify ascending ranking and suppression of rank column in output."""
    payload = {
        "columns": ["dept", "emp", "salary"],
        "group_ranking": {
            "partition_by": ["dept"],
            "order_by": "salary",
            "direction": "asc",
            "top_n": 1,
            "include_rank_column": False,
        },
    }

    res = client.post(f"/api/v1/datasets/{ranking_dataset}/analyze", json=payload)
    assert res.status_code == status.HTTP_200_OK
    rows = res.json()["result_rows"]
    assert len(rows) == 3

    # Check rank column excluded
    for r in rows:
        assert "rank" not in r

    # Lowest salaries: Sales (Dave, 80k), Eng (Hank, 150k), HR (Jack, 70k)
    by_dept = {r["dept"]: r for r in rows}
    assert by_dept["Sales"]["emp"] == "Dave"
    assert by_dept["Engineering"]["emp"] == "Hank"
    assert by_dept["HR"]["emp"] == "Jack"


def test_group_ranking_validation_errors(client: TestClient, ranking_dataset: str) -> None:
    """Verify rejection of invalid partition columns and non-numeric order_by."""
    # Invalid partition column
    res1 = client.post(
        f"/api/v1/datasets/{ranking_dataset}/analyze",
        json={
            "columns": ["dept", "salary"],
            "group_ranking": {
                "partition_by": ["non_existent_column"],
                "order_by": "salary",
            },
        },
    )
    assert res1.status_code == status.HTTP_400_BAD_REQUEST
    assert "does not exist in available query columns" in res1.json()["error"]["message"]

    # Invalid order_by column
    res2 = client.post(
        f"/api/v1/datasets/{ranking_dataset}/analyze",
        json={
            "columns": ["dept", "salary"],
            "group_ranking": {
                "partition_by": ["dept"],
                "order_by": "invalid_order_metric",
            },
        },
    )
    assert res2.status_code == status.HTTP_400_BAD_REQUEST
    assert "does not exist in available query columns" in res2.json()["error"]["message"]

    # Non-numeric order_by column
    res3 = client.post(
        f"/api/v1/datasets/{ranking_dataset}/analyze",
        json={
            "columns": ["dept", "emp", "salary"],
            "group_ranking": {
                "partition_by": ["dept"],
                "order_by": "emp",  # text column
            },
        },
    )
    assert res3.status_code == status.HTTP_400_BAD_REQUEST
    assert "must be numeric" in res3.json()["error"]["message"]


def test_time_series_all_five_intervals_and_boundaries(
    client: TestClient, temporal_dataset: str
) -> None:
    """Verify all 5 time intervals (Year, Quarter, Month, Week, Day), boundaries, and null safety."""
    # 1. Yearly
    res_y = client.post(
        f"/api/v1/datasets/{temporal_dataset}/analyze",
        json={
            "time_dimension": {"column": "event_date", "interval": "yearly"},
            "aggregations": [{"column": "amount", "function": "count", "alias": "count"}],
        },
    )
    assert res_y.status_code == status.HTTP_200_OK
    rows_y = res_y.json()["result_rows"]
    # Buckets: NULL (invalid and empty), 2024, 2025, 2026
    year_map = {r["event_date_yearly"]: r["count"] for r in rows_y if r["event_date_yearly"]}
    assert year_map["2024"] == 1  # Leap day
    assert year_map["2025"] == 1  # 2025-12-31
    assert year_map["2026"] == 4  # 4 events in 2026

    # 2. Quarterly
    res_q = client.post(
        f"/api/v1/datasets/{temporal_dataset}/analyze",
        json={
            "time_dimension": {"column": "event_date", "interval": "quarterly"},
            "aggregations": [{"column": "amount", "function": "count", "alias": "count"}],
        },
    )
    assert res_q.status_code == status.HTTP_200_OK
    rows_q = res_q.json()["result_rows"]
    q_map = {r["event_date_quarterly"]: r["count"] for r in rows_q if r["event_date_quarterly"]}
    assert q_map["2024-Q1"] == 1  # 2024-02-29
    assert q_map["2025-Q4"] == 1  # 2025-12-31
    assert q_map["2026-Q1"] == 2  # 2026-01-01 and 2026-03-31
    assert q_map["2026-Q2"] == 1  # 2026-04-01
    assert q_map["2026-Q4"] == 1  # 2026-11-23

    # 3. Monthly
    res_m = client.post(
        f"/api/v1/datasets/{temporal_dataset}/analyze",
        json={
            "time_dimension": {"column": "event_date", "interval": "monthly"},
            "aggregations": [{"column": "amount", "function": "count", "alias": "count"}],
        },
    )
    assert res_m.status_code == status.HTTP_200_OK
    m_map = {r["event_date_monthly"]: r["count"] for r in res_m.json()["result_rows"] if r["event_date_monthly"]}
    assert m_map["2024-02"] == 1
    assert m_map["2025-12"] == 1
    assert m_map["2026-01"] == 1
    assert m_map["2026-03"] == 1
    assert m_map["2026-04"] == 1
    assert m_map["2026-11"] == 1

    # 4. Weekly (ISO week %G-W%V)
    res_w = client.post(
        f"/api/v1/datasets/{temporal_dataset}/analyze",
        json={
            "time_dimension": {"column": "event_date", "interval": "weekly"},
            "aggregations": [{"column": "amount", "function": "count", "alias": "count"}],
        },
    )
    assert res_w.status_code == status.HTTP_200_OK
    w_map = {r["event_date_weekly"]: r["count"] for r in res_w.json()["result_rows"] if r["event_date_weekly"]}
    assert "2024-W09" in w_map  # 2024-02-29
    assert "2026-W01" in w_map  # 2025-12-31 / 2026-01-01 ISO week 1

    # 5. Daily
    res_d = client.post(
        f"/api/v1/datasets/{temporal_dataset}/analyze",
        json={
            "time_dimension": {"column": "event_date", "interval": "daily"},
            "aggregations": [{"column": "amount", "function": "sum", "alias": "sum"}],
        },
    )
    assert res_d.status_code == status.HTTP_200_OK
    d_map = {r["event_date_daily"]: r["sum"] for r in res_d.json()["result_rows"] if r["event_date_daily"]}
    assert d_map["2024-02-29"] == 100.0
    assert d_map["2025-12-31"] == 200.0
    assert d_map["2026-01-01"] == 300.0


def test_concurrency_and_connection_isolation(
    client: TestClient, sales_dataset: str, ranking_dataset: str
) -> None:
    """Verify that multiple concurrent analytical requests run in total isolation without interference."""
    import concurrent.futures

    def execute_query(dataset_id: str, col: str, expected_min_rows: int):
        payload = {"columns": [col]}
        res = client.post(f"/api/v1/datasets/{dataset_id}/analyze", json=payload)
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert len(data["result_rows"]) >= expected_min_rows
        return data["result_columns"]

    # Run 10 parallel queries across 2 different datasets and column projections
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = []
        for i in range(5):
            futures.append(executor.submit(execute_query, sales_dataset, "country", 8))
            futures.append(executor.submit(execute_query, ranking_dataset, "dept", 10))

        results = [f.result() for f in futures]

    assert len(results) == 10
    # Confirm correct column returned without collision
    for idx, cols in enumerate(results):
        if idx % 2 == 0:
            assert cols == ["country"]
        else:
            assert cols == ["dept"]
