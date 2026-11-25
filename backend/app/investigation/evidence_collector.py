"""Evidence collector extracting bounded, traceable evidence records from engine outputs."""

import uuid
from typing import Any, Dict, List, Optional
from app.schemas.analytics import AnalyticsResponse
from app.schemas.investigation import EvidenceRecord, StepExecutionRecord
from app.schemas.ml import AnomalyDetectionResponse, ClusteringResponse
from app.schemas.planning import PlanStep


class EvidenceCollector:
    """Extracts structured, immutable evidence records from deterministic engine execution responses."""

    @staticmethod
    def collect_evidence(
        investigation_id: str,
        step: PlanStep,
        step_record: StepExecutionRecord,
        engine_result: Any,
        dataset_id: str,
    ) -> Optional[EvidenceRecord]:
        """Convert engine response into structured EvidenceRecord."""
        if not engine_result:
            return None

        evidence_id = uuid.uuid4().hex
        referenced_cols: List[str] = []
        applied_filters: List[Dict[str, Any]] = []
        aggs_and_groups: Dict[str, Any] = {}
        result_summary: Dict[str, Any] = {}
        sample_size = 0
        warnings: List[str] = []
        provenance = "deterministic_engine"

        if isinstance(engine_result, AnalyticsResponse):
            provenance = "duckdb_analytics"
            referenced_cols = engine_result.selected_columns or []
            applied_filters = [f.model_dump() for f in engine_result.applied_filters]
            aggs_and_groups = {
                "grouping_dimensions": engine_result.grouping_dimensions,
                "aggregations": [a.model_dump() for a in engine_result.aggregations],
                "time_dimension": engine_result.time_dimension.model_dump() if engine_result.time_dimension else None,
                "group_ranking": engine_result.group_ranking.model_dump() if engine_result.group_ranking else None,
            }
            sample_size = engine_result.total_rows
            warnings = engine_result.warnings or []

            # Bound preview rows to maximum 15 rows
            bounded_rows = engine_result.result_rows[:15] if engine_result.result_rows else []
            result_summary = {
                "total_rows": engine_result.total_rows,
                "returned_rows": engine_result.returned_rows,
                "columns": engine_result.result_columns,
                "rows": bounded_rows,
                "statistics": engine_result.statistics.model_dump() if engine_result.statistics else None,
            }

            # If time-series, capture sequential points
            if engine_result.time_dimension and bounded_rows:
                date_key = engine_result.result_columns[0]
                val_key = engine_result.result_columns[1] if len(engine_result.result_columns) > 1 else None
                if val_key:
                    result_summary["time_series_points"] = [
                        {"period": str(r.get(date_key)), "value": r.get(val_key)}
                        for r in bounded_rows
                    ]

        elif isinstance(engine_result, AnomalyDetectionResponse):
            provenance = "sklearn_anomaly_detection"
            referenced_cols = engine_result.preprocessing_summary.selected_features or []
            sample_size = engine_result.total_rows_analyzed
            warnings = engine_result.warnings or []
            result_summary = {
                "algorithm": engine_result.algorithm,
                "anomaly_count": engine_result.anomalies_detected,
                "contamination_rate": engine_result.anomaly_percentage / 100.0 if engine_result.anomaly_percentage else 0.0,
                "evaluated_rows": engine_result.total_rows_analyzed,
                "top_anomalies": [a.model_dump() for a in engine_result.anomalies[:10]],
            }

        elif isinstance(engine_result, ClusteringResponse):
            provenance = "sklearn_clustering"
            referenced_cols = engine_result.preprocessing_summary.selected_features or []
            sample_size = engine_result.total_rows_analyzed
            warnings = engine_result.warnings or []
            result_summary = {
                "algorithm": engine_result.algorithm,
                "n_clusters": engine_result.cluster_count,
                "noise_points": engine_result.noise_count,
                "clusters": [c.model_dump() for c in engine_result.clusters],
                "evaluation": engine_result.evaluation.model_dump() if engine_result.evaluation else None,
            }

        return EvidenceRecord(
            evidence_id=evidence_id,
            investigation_id=investigation_id,
            step_id=step.step_id,
            operation_type=step.operation_type.value,
            source_dataset_id=dataset_id,
            referenced_columns=referenced_cols,
            applied_filters=applied_filters,
            aggregations_and_groupings=aggs_and_groups,
            result_summary=result_summary,
            sample_size=sample_size,
            execution_timestamp=step_record.completed_at or step_record.started_at or "",
            execution_duration_ms=step_record.duration_ms or 0.0,
            warnings=warnings,
            result_provenance=provenance,
        )
