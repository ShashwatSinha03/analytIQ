"""Dataset context builder extracting bounded metadata summaries for LLM planning."""

from typing import Any, Dict, List, Optional
from app.core.config import Settings, get_settings
from app.schemas.dataset import DatasetMetadata
from app.schemas.profiling import DatasetProfile


class DatasetContextBuilder:
    """Builds token-efficient, bounded dataset context representations for LLM prompts."""

    def __init__(self, settings: Optional[Settings] = None):
        self._settings = settings or get_settings()

    def build_context_dict(
        self,
        metadata: DatasetMetadata,
        profile: DatasetProfile,
    ) -> Dict[str, Any]:
        """Convert dataset metadata and statistical profile into a compact dictionary."""
        max_cols = self._settings.LLM_CONTEXT_MAX_COLUMNS
        columns_to_include = profile.columns[:max_cols]

        candidate_metrics: List[str] = []
        candidate_dates: List[str] = []
        candidate_dimensions: List[str] = []
        candidate_identifiers: List[str] = []

        columns_info: List[Dict[str, Any]] = []

        for col in columns_to_include:
            col_info: Dict[str, Any] = {
                "name": col.name,
                "type": col.inferred_type,
                "null_pct": round(col.null_percentage, 1),
            }

            if col.candidate_identifier:
                col_info["candidate_id"] = True
                candidate_identifiers.append(col.name)

            if col.candidate_datetime or col.inferred_type == "datetime":
                col_info["candidate_datetime"] = True
                candidate_dates.append(col.name)

            if col.inferred_type == "numeric":
                if not col.candidate_identifier:
                    candidate_metrics.append(col.name)
                if col.numeric_summary:
                    col_info["stats"] = {
                        "min": col.numeric_summary.min,
                        "max": col.numeric_summary.max,
                        "mean": round(col.numeric_summary.mean, 2) if col.numeric_summary.mean is not None else None,
                        "median": round(col.numeric_summary.median, 2) if col.numeric_summary.median is not None else None,
                    }
            elif col.inferred_type in ("categorical", "text"):
                if not col.candidate_identifier:
                    candidate_dimensions.append(col.name)
                if col.categorical_summary and col.categorical_summary.top_values:
                    # Include top 3 sample values
                    col_info["sample_values"] = [
                        tv.value for tv in col.categorical_summary.top_values[:3]
                    ]

            columns_info.append(col_info)

        return {
            "dataset_id": metadata.dataset_id,
            "filename": metadata.original_filename,
            "row_count": metadata.row_count,
            "column_count": metadata.column_count,
            "columns": columns_info,
            "candidate_metrics": candidate_metrics,
            "candidate_dates": candidate_dates,
            "candidate_dimensions": candidate_dimensions,
            "candidate_identifiers": candidate_identifiers,
            "columns_truncated": len(profile.columns) > max_cols,
        }

    def build_context_prompt(
        self,
        metadata: DatasetMetadata,
        profile: DatasetProfile,
    ) -> str:
        """Format dataset context into a structured, concise prompt string."""
        ctx = self.build_context_dict(metadata, profile)

        lines: List[str] = [
            f"Dataset Name: {ctx['filename']}",
            f"Dataset ID: {ctx['dataset_id']}",
            f"Total Rows: {ctx['row_count']}",
            f"Total Columns: {ctx['column_count']}",
            "",
            "Columns Available in Dataset:",
        ]

        for col in ctx["columns"]:
            parts = [f"- {col['name']} ({col['type']}, nulls: {col['null_pct']}%)"]
            if col.get("candidate_datetime"):
                parts.append("[Date/Time candidate]")
            if col.get("candidate_id"):
                parts.append("[Identifier candidate]")
            if "stats" in col:
                s = col["stats"]
                parts.append(f"[min={s.get('min')}, max={s.get('max')}, mean={s.get('mean')}, median={s.get('median')}]")
            if "sample_values" in col:
                parts.append(f"[samples={col['sample_values']}]")
            lines.append(" ".join(parts))

        if ctx["columns_truncated"]:
            lines.append(f"... (truncated, total {metadata.column_count} columns)")

        lines.extend([
            "",
            f"Candidate Numeric Metrics: {', '.join(ctx['candidate_metrics']) or 'None'}",
            f"Candidate Date Columns: {', '.join(ctx['candidate_dates']) or 'None'}",
            f"Candidate Dimensions: {', '.join(ctx['candidate_dimensions']) or 'None'}",
            f"Candidate Identifiers: {', '.join(ctx['candidate_identifiers']) or 'None'}",
        ])

        return "\n".join(lines)
