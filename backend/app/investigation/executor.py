"""Step execution dispatcher routing plan steps to deterministic engines."""

from datetime import datetime, timezone
import time
from typing import Any, Optional, Tuple
from app.analytics.engine import AnalyticsEngine
from app.core.exceptions import AnalytIQException
from app.core.logging import get_logger
from app.investigation.context_manager import ExecutionContextManager
from app.investigation.step_registry import get_request_builder
from app.ml.engine import MLEngine
from app.schemas.investigation import StepExecutionRecord, StepExecutionStatus
from app.schemas.planning import (
    OPERATION_PARAMETER_SCHEMAS,
    ExecutionEngine,
    PlanOperationType,
    PlanStep,
)

logger = get_logger(__name__)


class StepExecutor:
    """Dispatches validated plan steps to deterministic analytical or ML engines."""

    def __init__(
        self,
        analytics_engine: Optional[AnalyticsEngine] = None,
        ml_engine: Optional[MLEngine] = None,
    ):
        self.analytics_engine = analytics_engine or AnalyticsEngine()
        self.ml_engine = ml_engine or MLEngine()

    def execute_step(
        self,
        dataset_id: str,
        step: PlanStep,
        context_manager: ExecutionContextManager,
    ) -> Tuple[StepExecutionRecord, Optional[Any]]:
        """Execute a single plan step, returning telemetry and the engine output."""
        started_at = datetime.now(timezone.utc).isoformat()
        start_time = time.perf_counter()

        # 1. Parameter schema validation at execution boundary
        param_schema = OPERATION_PARAMETER_SCHEMAS.get(step.operation_type)
        if param_schema:
            try:
                param_schema.model_validate(step.parameters)
            except Exception as e:
                duration_ms = (time.perf_counter() - start_time) * 1000.0
                record = StepExecutionRecord(
                    step_id=step.step_id,
                    step_number=step.step_number,
                    operation_type=step.operation_type,
                    target_engine=step.target_engine,
                    status=StepExecutionStatus.FAILED,
                    parameters=step.parameters,
                    started_at=started_at,
                    completed_at=datetime.now(timezone.utc).isoformat(),
                    duration_ms=round(duration_ms, 2),
                    error_message=f"Parameter validation failed at execution boundary: {str(e)}",
                )
                return record, None

        # 2. Enrich parameters with context if applicable
        resolved_params = context_manager.resolve_step_parameters(
            step_id=step.step_id,
            base_parameters=step.parameters,
            depends_on=step.depends_on,
        )

        try:
            builder = get_request_builder(step.operation_type)
            request_obj = builder(resolved_params)
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            record = StepExecutionRecord(
                step_id=step.step_id,
                step_number=step.step_number,
                operation_type=step.operation_type,
                target_engine=step.target_engine,
                status=StepExecutionStatus.FAILED,
                parameters=step.parameters,
                started_at=started_at,
                completed_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round(duration_ms, 2),
                error_message=f"Failed to build engine request: {str(e)}",
            )
            return record, None

        # 3. Dispatch to engine
        engine_result = None
        try:
            if step.target_engine in (ExecutionEngine.DUCKDB, ExecutionEngine.SCIPY):
                engine_result = self.analytics_engine.execute(dataset_id=dataset_id, request=request_obj)
            elif step.target_engine == ExecutionEngine.SCIKIT_LEARN:
                if step.operation_type == PlanOperationType.DETECT_ANOMALIES:
                    engine_result = self.ml_engine.detect_anomalies(dataset_id=dataset_id, request=request_obj)
                elif step.operation_type == PlanOperationType.CLUSTER:
                    engine_result = self.ml_engine.cluster(dataset_id=dataset_id, request=request_obj)
                else:
                    raise ValueError(f"Unsupported ML operation: {step.operation_type}")
            else:
                raise ValueError(f"Unknown target engine: {step.target_engine}")

            duration_ms = (time.perf_counter() - start_time) * 1000.0
            completed_at = datetime.now(timezone.utc).isoformat()

            record = StepExecutionRecord(
                step_id=step.step_id,
                step_number=step.step_number,
                operation_type=step.operation_type,
                target_engine=step.target_engine,
                status=StepExecutionStatus.COMPLETED,
                parameters=step.parameters,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=round(duration_ms, 2),
            )
            return record, engine_result

        except AnalytIQException as e:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            logger.warning("Domain exception executing %s (%s): %s", step.step_id, step.operation_type, e.message)
            record = StepExecutionRecord(
                step_id=step.step_id,
                step_number=step.step_number,
                operation_type=step.operation_type,
                target_engine=step.target_engine,
                status=StepExecutionStatus.FAILED,
                parameters=step.parameters,
                started_at=started_at,
                completed_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round(duration_ms, 2),
                error_message=e.message,
            )
            return record, None

        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            logger.exception("Unexpected error executing %s: %s", step.step_id, e)
            record = StepExecutionRecord(
                step_id=step.step_id,
                step_number=step.step_number,
                operation_type=step.operation_type,
                target_engine=step.target_engine,
                status=StepExecutionStatus.FAILED,
                parameters=step.parameters,
                started_at=started_at,
                completed_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round(duration_ms, 2),
                error_message=f"Execution error: {str(e)}",
            )
            return record, None
