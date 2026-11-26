"""Main analytics execution engine coordinating planning, DuckDB execution, and statistics."""

from contextlib import contextmanager
import threading
import time
from typing import Optional
import duckdb
from app.analytics.dataset_loader import DatasetLoader
from app.analytics.query_builder import QueryBuilder
from app.analytics.query_planner import QueryPlanner
from app.analytics.result_formatter import format_analytics_result
from app.analytics.statistics import compute_correlation_analysis, compute_group_comparison
from app.core.config import get_settings
from app.core.exceptions import (
    DatasetNotFoundException,
    QueryExecutionException,
    QueryTimeoutException,
    QueryValidationException,
)
from app.core.logging import get_logger
from app.ingestion.metadata_store import LocalMetadataStore, MetadataStore
from app.ingestion.storage import LocalFileStorage, StorageBackend
from app.schemas.analytics import (
    AnalyticsRequest,
    AnalyticsResponse,
    ColumnSchemaInfo,
    DatasetPreviewResponse,
    DatasetSchemaResponse,
)

logger = get_logger(__name__)


@contextmanager
def duckdb_timeout_watchdog(connection: duckdb.DuckDBPyConnection, timeout_seconds: float):
    """Enforces execution timeout by triggering connection.interrupt() via a watchdog timer."""
    timer = threading.Timer(timeout_seconds, connection.interrupt)
    timer.start()
    try:
        yield
    except duckdb.InterruptException:
        logger.warning("DuckDB query interrupted after exceeding timeout of %.2f seconds", timeout_seconds)
        raise QueryTimeoutException(
            message=f"Query execution timed out after {timeout_seconds:.1f} seconds.",
            timeout_seconds=timeout_seconds,
        )
    finally:
        timer.cancel()


class AnalyticsEngine:
    """Deterministic analytical engine powered by in-memory DuckDB and SciPy."""

    def __init__(
        self,
        storage: Optional[StorageBackend] = None,
        metadata_store: Optional[MetadataStore] = None,
    ):
        self.storage = storage or LocalFileStorage()
        self.metadata_store = metadata_store or LocalMetadataStore()
        self.loader = DatasetLoader(storage=self.storage, metadata_store=self.metadata_store)

    def get_dataset_schema(self, dataset_id: str) -> DatasetSchemaResponse:
        """Retrieve column schema, types, and counts for query construction."""
        metadata = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        profile = self.metadata_store.get_profile(dataset_id)
        if not profile:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        columns_info = [
            ColumnSchemaInfo(
                name=c.name,
                inferred_type=c.inferred_type,
                null_count=c.null_count,
                unique_count=c.unique_count,
                candidate_datetime=c.candidate_datetime,
                candidate_identifier=c.candidate_identifier,
            )
            for c in profile.columns
        ]

        return DatasetSchemaResponse(
            dataset_id=dataset_id,
            original_filename=metadata.original_filename,
            file_format=metadata.file_format,
            row_count=metadata.row_count,
            column_count=metadata.column_count,
            columns=columns_info,
        )

    def get_dataset_preview(
        self, dataset_id: str, limit: int = 10, offset: int = 0
    ) -> DatasetPreviewResponse:
        """Retrieve paginated preview rows directly from the dataset."""
        metadata = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        if limit < 1 or limit > 100:
            raise QueryValidationException("Preview limit must be between 1 and 100.")
        if offset < 0:
            raise QueryValidationException("Preview offset cannot be negative.")

        with self.loader.load_duckdb_session(dataset_id) as con:
            cursor = con.execute("SELECT * FROM dataset_table LIMIT ? OFFSET ?", [limit, offset])
            columns = [desc[0] for desc in cursor.description]
            raw_rows = cursor.fetchall()

        rows = []
        for raw in raw_rows:
            rows.append({col: val for col, val in zip(columns, raw)})

        return DatasetPreviewResponse(
            dataset_id=dataset_id,
            columns=columns,
            rows=rows,
            total_rows=metadata.row_count,
            limit=limit,
            offset=offset,
        )

    def execute(self, dataset_id: str, request: AnalyticsRequest) -> AnalyticsResponse:
        """Validate and execute a structured analytical request."""
        start_time = time.perf_counter()

        # 1. Resolve dataset metadata & profile
        metadata = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        profile = self.metadata_store.get_profile(dataset_id)
        if not profile:
            raise DatasetNotFoundException(dataset_id=dataset_id)

        # 2. Compile and validate query plan
        plan = QueryPlanner.plan(request=request, metadata=metadata, profile=profile)

        # 3. Determine query timeout
        settings = get_settings()
        timeout_sec = plan.timeout_seconds if plan.timeout_seconds is not None else settings.QUERY_TIMEOUT_SECONDS

        # 4. Load in-memory DuckDB session
        with self.loader.load_duckdb_session(dataset_id) as con:
            try:
                with duckdb_timeout_watchdog(con, timeout_sec):
                    # 5. Handle Correlation Analysis
                    if plan.operation_type == "correlation":
                        stat_res, result_rows, warnings = compute_correlation_analysis(con, plan)
                        duration_ms = (time.perf_counter() - start_time) * 1000.0
                        total_cnt = stat_res.sample_size if stat_res else len(result_rows)
                        return AnalyticsResponse(
                            dataset_id=dataset_id,
                            operation_type=plan.operation_type,
                            selected_columns=[plan.correlation.x_column, plan.correlation.y_column],
                            applied_filters=plan.filters,
                            aggregations=[],
                            grouping_dimensions=[],
                            time_dimension=None,
                            group_ranking=None,
                            result_columns=["x_column", "y_column", "method", "sample_size", "coefficient", "p_value"],
                            result_rows=result_rows,
                            total_matching_records=total_cnt,
                            total_rows=len(result_rows),
                            returned_rows=len(result_rows),
                            applied_limit=plan.limit,
                            applied_offset=plan.offset,
                            execution_duration_ms=round(duration_ms, 2),
                            warnings=warnings,
                            execution_status="success",
                            statistics=stat_res,
                        )

                    # 6. Handle Group-Level Statistical Comparison
                    if plan.operation_type == "comparison":
                        stat_res, result_rows, warnings = compute_group_comparison(con, plan)
                        duration_ms = (time.perf_counter() - start_time) * 1000.0
                        result_cols = (
                            list(result_rows[0].keys())
                            if result_rows
                            else ["group_value", "count", "mean", "median", "std", "variance", "min", "max"]
                        )
                        total_cnt = sum(r.get("count", 0) for r in result_rows) if result_rows else 0
                        return AnalyticsResponse(
                            dataset_id=dataset_id,
                            operation_type=plan.operation_type,
                            selected_columns=[plan.comparison.metric_column, plan.comparison.group_column],
                            applied_filters=plan.filters,
                            aggregations=[],
                            grouping_dimensions=[plan.comparison.group_column],
                            time_dimension=None,
                            group_ranking=None,
                            result_columns=result_cols,
                            result_rows=result_rows,
                            total_matching_records=total_cnt,
                            total_rows=len(result_rows),
                            returned_rows=len(result_rows),
                            applied_limit=plan.limit,
                            applied_offset=plan.offset,
                            execution_duration_ms=round(duration_ms, 2),
                            warnings=warnings,
                            execution_status="success",
                            statistics=stat_res,
                        )

                    # 7. Standard SQL / Group-Ranking / Aggregation Analytical Execution
                    (
                        main_sql,
                        count_sql,
                        raw_count_sql,
                        main_params,
                        count_params,
                        raw_count_params,
                    ) = QueryBuilder.build_sql(plan)

                    # Run raw matching records count query
                    total_matching_records = con.execute(raw_count_sql, raw_count_params).fetchone()[0]

                    # Run total count query (partitions/groups or filtered rows)
                    total_matched = con.execute(count_sql, count_params).fetchone()[0]

                    # Run main analytical query
                    cursor = con.execute(main_sql, main_params)
                    cursor_desc = cursor.description
                    rows = cursor.fetchall()

                    duration_ms = (time.perf_counter() - start_time) * 1000.0

                    return format_analytics_result(
                        dataset_id=dataset_id,
                        plan=plan,
                        cursor_description=cursor_desc,
                        raw_rows=rows,
                        total_matched_count=total_matched,
                        total_matching_records=total_matching_records,
                        duration_ms=duration_ms,
                    )

            except (QueryValidationException, QueryTimeoutException):
                raise
            except Exception as err:
                logger.error("DuckDB execution failure for dataset %s: %s", dataset_id, err)
                raise QueryExecutionException(f"Analytical execution error: {str(err)}")
