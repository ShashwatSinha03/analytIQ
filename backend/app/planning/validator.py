"""Deterministic validation engine for analytical investigation plans."""

import re
from typing import Any, Dict, List, Optional, Set
from pydantic import ValidationError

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
    OPERATION_PARAMETER_SCHEMAS,
    AssumptionCategory,
    ExecutionEngine,
    InvestigationPlan,
    PlanAssumption,
    PlanOperationType,
    PlanStep,
    PlanValidationResult,
)
from app.schemas.profiling import ColumnProfile

# Supplementary defense-in-depth: Regex scanner for SQL and Python execution attempts
FORBIDDEN_CODE_PATTERNS = [
    re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|EXEC|UNION|TRUNCATE)\b", re.IGNORECASE),
    re.compile(r"(--|/\*|\*/|;\s*(?:SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|EXEC|UNION|TRUNCATE))\b", re.IGNORECASE),
    re.compile(r"\b(import|eval|exec|compile|__import__|os\.system|subprocess)\b", re.IGNORECASE),
    re.compile(r"```(python|sql|bash|sh)", re.IGNORECASE),
]


class PlanValidator:
    """Validates structural, semantic, capability, mapping consistency, and safety rules of an InvestigationPlan."""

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
        """Verify that every column in the list exists in the dataset schema."""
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
            stmt = assumption.statement if isinstance(assumption, PlanAssumption) else str(assumption)
            self._check_code_injection(stmt, "assumptions", errors)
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
        mapped_columns: Set[str] = set()

        for m in plan.mapped_metrics:
            if m.mapped_column:
                self._validate_numeric_column(m.mapped_column, f"mapped metric '{m.user_term}'", errors)
                mapped_columns.add(m.mapped_column)
            elif not m.is_ambiguous and m.confidence > 0.0:
                warnings.append(f"Metric term '{m.user_term}' could not be mapped to any dataset column.")

        for d in plan.mapped_dimensions:
            if d.mapped_column:
                self._validate_columns_exist([d.mapped_column], f"mapped dimension '{d.user_term}'", errors)
                mapped_columns.add(d.mapped_column)
            elif not d.is_ambiguous and d.confidence > 0.0:
                warnings.append(f"Dimension term '{d.user_term}' could not be mapped to any dataset column.")

        # 5. Validate assumptions classification
        for idx, assumption in enumerate(plan.assumptions, start=1):
            if isinstance(assumption, PlanAssumption):
                if assumption.category not in (AssumptionCategory.VERIFIED, AssumptionCategory.INFERRED, AssumptionCategory.UNVERIFIED):
                    errors.append(f"Assumption #{idx} has invalid category '{assumption.category}'.")

        # 6. Validate step structure, sequence, dependencies, schemas, and column mapping consistency
        valid_step_ids: Set[str] = set()

        for idx, step in enumerate(plan.steps, start=1):
            step_label = f"Step {step.step_number} ({step.step_id})"

            # Security scan on step fields
            self._check_code_injection(step.description, f"{step_label} description", errors)
            self._check_code_injection(step.expected_output, f"{step_label} expected_output", errors)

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

            # Validate engine suitability allowlist
            if step.target_engine not in (ExecutionEngine.DUCKDB, ExecutionEngine.SCIKIT_LEARN, ExecutionEngine.SCIPY):
                errors.append(f"{step_label} specifies unsupported target engine '{step.target_engine}'.")

            # Validate operation type allowlist
            if step.operation_type not in OPERATION_PARAMETER_SCHEMAS:
                errors.append(f"{step_label} specifies unsupported operation_type '{step.operation_type}'.")
                continue

            # Strict Pydantic parameter schema validation (forbids unexpected fields and validates types/bounds)
            param_cls = OPERATION_PARAMETER_SCHEMAS[step.operation_type]
            try:
                param_cls.model_validate(step.parameters)
            except ValidationError as val_err:
                for err in val_err.errors():
                    field_name = ".".join(str(loc) for loc in err.get("loc", []))
                    errors.append(f"{step_label} invalid parameter '{field_name}': {err.get('msg', 'validation error')}")

            # Column existence, type compatibility, and Mapping Consistency
            referenced_cols = self._extract_referenced_columns(step)
            for col in referenced_cols:
                # 1. Must exist in dataset
                if col not in self.col_names:
                    errors.append(f"Nonexistent column '{col}' referenced in {step_label}.")
                else:
                    # 2. Must be tracked in mapped_metrics or mapped_dimensions
                    if col not in mapped_columns:
                        errors.append(
                            f"Column mapping inconsistency: Column '{col}' referenced in {step_label} "
                            f"has no corresponding entry in mapped_metrics or mapped_dimensions."
                        )

            # Validate operation specific semantics
            self._validate_step_semantics(step, step_label, errors, warnings)

            valid_step_ids.add(step.step_id)

        # Validate filters column mapping consistency
        for f_idx, flt in enumerate(plan.filters, start=1):
            f_col = flt.get("column") or flt.get("term")
            if f_col:
                if f_col not in self.col_names and f_col not in mapped_columns:
                    errors.append(f"Filter #{f_idx} references unmapped/nonexistent column '{f_col}'.")

        return PlanValidationResult(
            valid=(len(errors) == 0),
            errors=errors,
            warnings=warnings,
        )

    def _extract_referenced_columns(self, step: PlanStep) -> List[str]:
        """Extract all column names referenced in the step's parameters."""
        params = step.parameters
        cols: List[str] = []

        for key in ("column", "date_column", "metric_column", "group_column", "x_column", "y_column", "order_by"):
            val = params.get(key)
            if val and isinstance(val, str):
                cols.append(val)

        for list_key in ("group_by", "partition_by", "features"):
            val = params.get(list_key)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, str):
                        cols.append(item)
            elif isinstance(val, str):
                cols.append(val)

        return list(dict.fromkeys(cols))

    def _validate_step_semantics(
        self,
        step: PlanStep,
        step_label: str,
        errors: List[str],
        warnings: List[str],
    ) -> None:
        """Validate detailed analytical type compatibility for each operation."""
        params = step.parameters
        op = step.operation_type

        if op == PlanOperationType.AGGREGATE:
            func_name = params.get("function")
            if func_name:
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
                except ValueError:
                    errors.append(f"{step_label}: Unsupported aggregation function '{func_name}'.")

        elif op == PlanOperationType.TIME_SERIES:
            date_col = params.get("date_column")
            if date_col:
                self._validate_datetime_column(date_col, f"{step_label} date_column", errors)

            metric_col = params.get("metric_column")
            if metric_col:
                self._validate_numeric_column(metric_col, f"{step_label} metric_column", errors)

        elif op == PlanOperationType.COMPARE:
            metric_col = params.get("metric_column")
            group_col = params.get("group_column")
            if metric_col:
                self._validate_numeric_column(metric_col, f"{step_label} compare metric", errors)
            if group_col:
                self._validate_columns_exist([group_col], f"{step_label} compare group", errors)

        elif op == PlanOperationType.CORRELATE:
            x_col = params.get("x_column")
            y_col = params.get("y_column")
            if x_col:
                self._validate_numeric_column(x_col, f"{step_label} x_column", errors)
            if y_col:
                self._validate_numeric_column(y_col, f"{step_label} y_column", errors)

        elif op == PlanOperationType.RANK:
            order_by = params.get("order_by")
            if order_by and order_by in self.col_names:
                # If ordering by an existing column, verify it's numeric
                self._validate_numeric_column(order_by, f"{step_label} order_by", errors)
