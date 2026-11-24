"""Deterministic validation engine for analytical investigation plans."""

import re
from typing import Any, Dict, List, Optional, Set
from app.core.config import Settings, get_settings
from app.schemas.analytics import (
    AggregationFunction,
    CorrelationMethod,
    FilterOperator,
    RankingMethod,
    SortDirection,
    TimeInterval,
)
from app.schemas.ml import AnomalyAlgorithm, ClusteringAlgorithm
from app.schemas.planning import (
    ExecutionEngine,
    InvestigationPlan,
    PlanOperationType,
    PlanStep,
    PlanValidationResult,
)
from app.schemas.profiling import ColumnProfile

# Security forbidden patterns (arbitrary SQL or Python code)
FORBIDDEN_CODE_PATTERNS = [
    re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|EXEC|UNION|TRUNCATE)\b", re.IGNORECASE),
    re.compile(r"(--|;|/\*|\*/)", re.IGNORECASE),
    re.compile(r"\b(import|eval|exec|compile|__import__|os\.system|subprocess)\b", re.IGNORECASE),
    re.compile(r"```(python|sql|bash|sh)", re.IGNORECASE),
]


class PlanValidator:
    """Validates structural, semantic, capability, and safety rules of an InvestigationPlan."""

    def __init__(self, columns: List[ColumnProfile], settings: Optional[Settings] = None):
        self.columns = columns
        self.settings = settings or get_settings()
        self.col_names: Set[str] = {c.name for c in columns}
        self.col_type_map: Dict[str, str] = {c.name: c.inferred_type for c in columns}
        self.col_profile_map: Dict[str, ColumnProfile] = {c.name: c for c in columns}

    def _check_code_injection(self, text: str, context_label: str, errors: List[str]) -> None:
        """Scan text fields for executable SQL or Python patterns."""
        if not text:
            return
        for pattern in FORBIDDEN_CODE_PATTERNS:
            if pattern.search(text):
                errors.append(
                    f"Security violation: Forbidden SQL or Python code pattern detected in {context_label}."
                )
                break

    def _validate_columns_exist(self, cols: List[str], context_label: str, errors: List[str]) -> None:
        """Verify that every column in the list exists in the dataset."""
        for col in cols:
            if col and col not in self.col_names:
                errors.append(f"Nonexistent column '{col}' referenced in {context_label}.")

    def _validate_numeric_column(self, col: str, context_label: str, errors: List[str]) -> None:
        """Ensure column exists and is numeric."""
        if not col:
            return
        if col not in self.col_names:
            errors.append(f"Nonexistent column '{col}' referenced in {context_label}.")
            return
        if self.col_type_map.get(col) != "numeric":
            errors.append(
                f"Column '{col}' in {context_label} must be numeric, but is '{self.col_type_map.get(col)}'."
            )

    def _validate_datetime_column(self, col: str, context_label: str, errors: List[str]) -> None:
        """Ensure column exists and is datetime compatible."""
        if not col:
            return
        if col not in self.col_names:
            errors.append(f"Nonexistent column '{col}' referenced in {context_label}.")
            return
        profile = self.col_profile_map.get(col)
        if not (self.col_type_map.get(col) == "datetime" or (profile and profile.candidate_datetime)):
            errors.append(
                f"Column '{col}' in {context_label} must be a datetime column, but is '{self.col_type_map.get(col)}'."
            )

    def validate_plan(self, plan: InvestigationPlan) -> PlanValidationResult:
        """Run comprehensive deterministic validation against the investigation plan."""
        errors: List[str] = []
        warnings: List[str] = []

        # 1. Security scan on textual fields
        self._check_code_injection(plan.original_question, "original_question", errors)
        for assumption in plan.assumptions:
            self._check_code_injection(assumption, "assumptions", errors)
        for warning in plan.warnings:
            self._check_code_injection(warning, "warnings", errors)
        for limitation in plan.limitations:
            self._check_code_injection(limitation, "limitations", errors)

        # 2. Clarification edge cases
        if plan.requires_clarification:
            if not plan.clarification:
                warnings.append("Plan marked as requires_clarification, but clarification details are empty.")
            # If clarification is required, an empty or partial step list is permissible
            if not plan.steps:
                return PlanValidationResult(valid=(len(errors) == 0), errors=errors, warnings=warnings)

        # 3. Maximum steps check
        max_steps = self.settings.LLM_MAX_PLAN_STEPS
        if len(plan.steps) > max_steps:
            errors.append(f"Plan exceeds maximum permitted step limit of {max_steps} (has {len(plan.steps)}).")

        # 4. Validate mapped metrics and dimensions
        for m in plan.mapped_metrics:
            if m.mapped_column:
                self._validate_numeric_column(m.mapped_column, f"mapped metric '{m.user_term}'", errors)
            elif not m.is_ambiguous and m.confidence > 0.0:
                warnings.append(f"Metric term '{m.user_term}' could not be mapped to any dataset column.")

        for d in plan.mapped_dimensions:
            if d.mapped_column:
                self._validate_columns_exist([d.mapped_column], f"mapped dimension '{d.user_term}'", errors)

        # 5. Validate step structure, sequence, and dependencies
        valid_step_ids: Set[str] = set()

        for idx, step in enumerate(plan.steps, start=1):
            step_label = f"Step {step.step_number} ({step.step_id})"

            # Security scan on step fields
            self._check_code_injection(step.description, f"{step_label} description", errors)
            self._check_code_injection(step.expected_output, f"{step_label} expected_output", errors)
            for k, v in step.parameters.items():
                if isinstance(v, str):
                    self._check_code_injection(v, f"{step_label} parameter '{k}'", errors)

            # Step numbering sequence check
            if step.step_number != idx:
                errors.append(f"{step_label} has non-sequential step_number {step.step_number} (expected {idx}).")

            # Duplicate step ID check
            if step.step_id in valid_step_ids:
                errors.append(f"Duplicate step ID '{step.step_id}' in plan.")

            # Dependency validation (must strictly depend on earlier steps)
            for dep in step.depends_on:
                if dep not in valid_step_ids:
                    errors.append(
                        f"{step_label} depends on '{dep}', which is either a forward reference or does not exist."
                    )

            # Validate engine suitability
            if step.target_engine not in (ExecutionEngine.DUCKDB, ExecutionEngine.SCIKIT_LEARN, ExecutionEngine.SCIPY):
                errors.append(f"{step_label} specifies unsupported target engine '{step.target_engine}'.")

            # Validate operation specific requirements
            self._validate_step_operation(step, step_label, errors, warnings)

            valid_step_ids.add(step.step_id)

        return PlanValidationResult(
            valid=(len(errors) == 0),
            errors=errors,
            warnings=warnings,
        )

    def _validate_step_operation(
        self,
        step: PlanStep,
        step_label: str,
        errors: List[str],
        warnings: List[str],
    ) -> None:
        """Validate parameter schema and column compatibility for a given operation type."""
        params = step.parameters
        op = step.operation_type

        if op == PlanOperationType.AGGREGATE:
            # Check aggregation function
            func_name = params.get("function")
            if not func_name:
                errors.append(f"{step_label}: Aggregate operation missing required 'function' parameter.")
            else:
                try:
                    agg_func = AggregationFunction(func_name)
                    col = params.get("column")
                    if agg_func in (
                        AggregationFunction.SUM,
                        AggregationFunction.AVERAGE,
                        AggregationFunction.MEDIAN,
                        AggregationFunction.STANDARD_DEVIATION,
                        AggregationFunction.VARIANCE,
                    ):
                        if not col:
                            errors.append(f"{step_label}: Aggregation '{agg_func.value}' requires a column.")
                        else:
                            self._validate_numeric_column(col, f"{step_label} aggregation column", errors)
                    elif col:
                        self._validate_columns_exist([col], f"{step_label} column", errors)
                except ValueError:
                    errors.append(f"{step_label}: Unsupported aggregation function '{func_name}'.")

            group_by = params.get("group_by")
            if group_by:
                if isinstance(group_by, list):
                    self._validate_columns_exist(group_by, f"{step_label} group_by", errors)
                elif isinstance(group_by, str):
                    self._validate_columns_exist([group_by], f"{step_label} group_by", errors)

        elif op == PlanOperationType.TIME_SERIES:
            date_col = params.get("date_column") or params.get("column")
            if not date_col:
                errors.append(f"{step_label}: Time series operation missing required 'date_column' parameter.")
            else:
                self._validate_datetime_column(date_col, f"{step_label} date_column", errors)

            interval = params.get("interval")
            if interval:
                try:
                    TimeInterval(interval)
                except ValueError:
                    errors.append(f"{step_label}: Unsupported time interval '{interval}'.")

            metric_col = params.get("metric_column")
            if metric_col:
                self._validate_numeric_column(metric_col, f"{step_label} metric_column", errors)

        elif op == PlanOperationType.FILTER:
            col = params.get("column")
            if not col:
                errors.append(f"{step_label}: Filter operation missing required 'column' parameter.")
            else:
                self._validate_columns_exist([col], f"{step_label} filter column", errors)

            op_str = params.get("operator")
            if op_str:
                try:
                    FilterOperator(op_str)
                except ValueError:
                    errors.append(f"{step_label}: Unsupported filter operator '{op_str}'.")

        elif op == PlanOperationType.COMPARE:
            metric_col = params.get("metric_column")
            group_col = params.get("group_column")
            if not metric_col or not group_col:
                errors.append(f"{step_label}: Compare operation requires 'metric_column' and 'group_column'.")
            else:
                self._validate_numeric_column(metric_col, f"{step_label} compare metric", errors)
                self._validate_columns_exist([group_col], f"{step_label} compare group", errors)

        elif op == PlanOperationType.CORRELATE:
            x_col = params.get("x_column")
            y_col = params.get("y_column")
            if not x_col or not y_col:
                errors.append(f"{step_label}: Correlate operation requires 'x_column' and 'y_column'.")
            else:
                self._validate_numeric_column(x_col, f"{step_label} x_column", errors)
                self._validate_numeric_column(y_col, f"{step_label} y_column", errors)

            method = params.get("method")
            if method:
                try:
                    CorrelationMethod(method)
                except ValueError:
                    errors.append(f"{step_label}: Unsupported correlation method '{method}'.")

        elif op == PlanOperationType.RANK:
            order_by = params.get("order_by")
            if not order_by:
                errors.append(f"{step_label}: Rank operation requires 'order_by' column parameter.")
            else:
                self._validate_columns_exist([order_by], f"{step_label} order_by", errors)

            partition_by = params.get("partition_by")
            if partition_by:
                if isinstance(partition_by, list):
                    self._validate_columns_exist(partition_by, f"{step_label} partition_by", errors)
                elif isinstance(partition_by, str):
                    self._validate_columns_exist([partition_by], f"{step_label} partition_by", errors)

        elif op == PlanOperationType.DETECT_ANOMALIES:
            algo = params.get("algorithm", "isolation_forest")
            try:
                AnomalyAlgorithm(algo)
            except ValueError:
                errors.append(f"{step_label}: Unsupported anomaly algorithm '{algo}'.")

            features = params.get("features")
            if features and isinstance(features, list):
                self._validate_columns_exist(features, f"{step_label} anomaly features", errors)

        elif op == PlanOperationType.CLUSTER:
            algo = params.get("algorithm", "kmeans")
            try:
                ClusteringAlgorithm(algo)
            except ValueError:
                errors.append(f"{step_label}: Unsupported clustering algorithm '{algo}'.")

            features = params.get("features")
            if features and isinstance(features, list):
                self._validate_columns_exist(features, f"{step_label} cluster features", errors)
