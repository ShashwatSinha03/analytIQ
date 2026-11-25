"""Step registry mapping validated plan operations to deterministic engine request builders."""

from typing import Any, Callable, Dict
from app.core.exceptions import InvestigationValidationException
from app.schemas.analytics import (
    AggregationClause,
    AggregationFunction,
    AnalyticsRequest,
    CorrelationMethod,
    CorrelationRequest,
    FilterClause,
    FilterOperator,
    GroupRanking,
    RankingMethod,
    SortClause,
    SortDirection,
    StatisticalComparisonRequest,
    TimeDimension,
    TimeInterval,
)
from app.schemas.ml import (
    AnomalyAlgorithm,
    AnomalyDetectionRequest,
    ClusteringAlgorithm,
    ClusteringRequest,
)
from app.schemas.planning import PlanOperationType


def build_aggregate_request(params: Dict[str, Any]) -> AnalyticsRequest:
    func_str = params.get("function", "count")
    col = params.get("column")
    group_by = params.get("group_by")
    if isinstance(group_by, str):
        group_by = [group_by]

    return AnalyticsRequest(
        aggregations=[AggregationClause(column=col, function=AggregationFunction(func_str))],
        group_by=group_by,
        limit=100,
    )


def build_filter_request(params: Dict[str, Any]) -> AnalyticsRequest:
    col = params["column"]
    op = params.get("operator", "equals")
    val = params.get("value")

    return AnalyticsRequest(
        filters=[FilterClause(column=col, operator=FilterOperator(op), value=val)],
        limit=100,
    )


def build_time_series_request(params: Dict[str, Any]) -> AnalyticsRequest:
    date_col = params.get("date_column") or params.get("column")
    interval = params.get("interval", "monthly")
    metric_col = params.get("metric_column")
    func_str = params.get("function", "sum")

    aggs = []
    if metric_col:
        aggs.append(AggregationClause(column=metric_col, function=AggregationFunction(func_str)))
    else:
        aggs.append(AggregationClause(column=None, function=AggregationFunction.COUNT))

    return AnalyticsRequest(
        time_dimension=TimeDimension(column=date_col, interval=TimeInterval(interval)),
        aggregations=aggs,
        sort_by=[SortClause(column=f"{date_col}_{interval}", direction=SortDirection.ASC)],
        limit=1000,
    )


def build_compare_request(params: Dict[str, Any]) -> AnalyticsRequest:
    metric_col = params["metric_column"]
    group_col = params["group_column"]

    return AnalyticsRequest(
        comparison=StatisticalComparisonRequest(metric_column=metric_col, group_column=group_col),
        limit=100,
    )


def build_correlate_request(params: Dict[str, Any]) -> AnalyticsRequest:
    x_col = params["x_column"]
    y_col = params["y_column"]
    method = params.get("method", "pearson")

    return AnalyticsRequest(
        correlation=CorrelationRequest(x_column=x_col, y_column=y_col, method=CorrelationMethod(method)),
    )


def build_rank_request(params: Dict[str, Any]) -> AnalyticsRequest:
    order_by = params["order_by"]
    direction = params.get("direction", "desc")
    top_n = int(params.get("top_n", 5))
    partition_by = params.get("partition_by") or []
    if isinstance(partition_by, str):
        partition_by = [partition_by]
    ranking_method = params.get("ranking_method", "dense_rank")

    return AnalyticsRequest(
        group_ranking=GroupRanking(
            partition_by=partition_by if partition_by else [order_by],
            order_by=order_by,
            direction=SortDirection(direction),
            top_n=top_n,
            ranking_method=RankingMethod(ranking_method),
        ),
        limit=100,
    )


def build_anomaly_request(params: Dict[str, Any]) -> AnomalyDetectionRequest:
    algo = params.get("algorithm", "isolation_forest")
    features = params.get("features")
    contamination = float(params.get("contamination", 0.05))
    z_score = float(params.get("z_score_threshold", 3.0))

    return AnomalyDetectionRequest(
        algorithm=AnomalyAlgorithm(algo),
        features=features,
        contamination=contamination,
        z_score_threshold=z_score,
    )


def build_clustering_request(params: Dict[str, Any]) -> ClusteringRequest:
    algo = params.get("algorithm", "kmeans")
    features = params.get("features")
    k = int(params.get("k", 3))
    eps = float(params.get("eps", 0.5))
    min_samples = int(params.get("min_samples", 5))

    return ClusteringRequest(
        algorithm=ClusteringAlgorithm(algo),
        features=features,
        k=k,
        eps=eps,
        min_samples=min_samples,
        compute_evaluation=True,
    )


STEP_REQUEST_BUILDERS: Dict[PlanOperationType, Callable[[Dict[str, Any]], Any]] = {
    PlanOperationType.AGGREGATE: build_aggregate_request,
    PlanOperationType.FILTER: build_filter_request,
    PlanOperationType.TIME_SERIES: build_time_series_request,
    PlanOperationType.COMPARE: build_compare_request,
    PlanOperationType.CORRELATE: build_correlate_request,
    PlanOperationType.RANK: build_rank_request,
    PlanOperationType.DETECT_ANOMALIES: build_anomaly_request,
    PlanOperationType.CLUSTER: build_clustering_request,
}


def get_request_builder(operation_type: PlanOperationType) -> Callable[[Dict[str, Any]], Any]:
    """Retrieve builder translating plan parameters into engine request model."""
    if operation_type not in STEP_REQUEST_BUILDERS:
        raise InvestigationValidationException(f"Unsupported operation type: {operation_type}")
    return STEP_REQUEST_BUILDERS[operation_type]
