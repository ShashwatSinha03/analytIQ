"""Investigation orchestrator managing lifecycle, step dispatching, evidence, and reporting."""

import asyncio
from datetime import datetime, timezone
import threading
import time
import uuid
from typing import List, Optional, Set
from app.analytics.engine import AnalyticsEngine
from app.core.config import Settings, get_settings
from app.core.exceptions import (
    DatasetNotFoundException,
    InvestigationConcurrencyException,
    InvestigationNotFoundException,
    InvestigationTimeoutException,
    InvestigationValidationException,
)
from app.core.logging import get_logger
from app.ingestion.metadata_store import LocalMetadataStore, MetadataStore
from app.ingestion.storage import LocalFileStorage, StorageBackend
from app.investigation.context_manager import ExecutionContextManager
from app.investigation.dependency_resolver import DependencyResolver
from app.investigation.evidence_collector import EvidenceCollector
from app.investigation.executor import StepExecutor
from app.investigation.finding_generator import FindingGenerator
from app.investigation.finding_verifier import FindingVerifier
from app.investigation.report_builder import ReportBuilder
from app.investigation.storage import InvestigationStore, LocalInvestigationStore
from app.llm.client import GroqClient
from app.ml.engine import MLEngine
from app.planning.planner import InvestigationPlanner
from app.planning.validator import PlanValidator
from app.schemas.investigation import (
    EvidenceRecord,
    FindingRecord,
    InvestigationRecord,
    InvestigationStatus,
    StepExecutionRecord,
    StepExecutionStatus,
)
from app.schemas.planning import InvestigationPlan, PlanStep

logger = get_logger(__name__)


class InvestigationOrchestrator:
    """Central orchestrator for autonomous analytical investigations with in-process resource governance.

    Note: Concurrency limits are strictly in-process (per Python process/worker). They do not enforce
    a distributed or deployment-wide concurrency ceiling across multi-worker or multi-container deployments.
    """

    # In-process concurrency tracking across orchestrator instances within the current Python process
    _active_investigations_lock = threading.Lock()
    _active_investigations_count = 0

    def __init__(
        self,
        investigation_store: Optional[InvestigationStore] = None,
        metadata_store: Optional[MetadataStore] = None,
        storage: Optional[StorageBackend] = None,
        analytics_engine: Optional[AnalyticsEngine] = None,
        ml_engine: Optional[MLEngine] = None,
        planner: Optional[InvestigationPlanner] = None,
        groq_client: Optional[GroqClient] = None,
        settings: Optional[Settings] = None,
    ):
        self.settings = settings or get_settings()
        self.investigation_store = investigation_store or LocalInvestigationStore(self.settings.INVESTIGATION_STORAGE_DIR)
        self.metadata_store = metadata_store or LocalMetadataStore(self.settings.METADATA_STORAGE_DIR)
        self.storage = storage or LocalFileStorage(self.settings.DATA_STORAGE_DIR)
        self.analytics_engine = analytics_engine or AnalyticsEngine(storage=self.storage, metadata_store=self.metadata_store)
        self.ml_engine = ml_engine or MLEngine(storage=self.storage, metadata_store=self.metadata_store)
        self.groq_client = groq_client or GroqClient(self.settings)
        self.planner = planner or InvestigationPlanner(metadata_store=self.metadata_store, groq_client=self.groq_client, settings=self.settings)
        self.executor = StepExecutor(analytics_engine=self.analytics_engine, ml_engine=self.ml_engine)
        self.report_builder = ReportBuilder(groq_client=self.groq_client)

    async def run_investigation(
        self,
        dataset_id: str,
        question: str,
        plan: Optional[InvestigationPlan] = None,
    ) -> InvestigationRecord:
        """Execute a full autonomous investigation under concurrency and resource governance."""
        # 0. Enforce per-process simultaneous investigations concurrency ceiling
        max_simultaneous = self.settings.MAX_SIMULTANEOUS_INVESTIGATIONS
        with InvestigationOrchestrator._active_investigations_lock:
            if InvestigationOrchestrator._active_investigations_count >= max_simultaneous:
                logger.warning(
                    "In-process simultaneous investigation limit reached (%d/%d)",
                    InvestigationOrchestrator._active_investigations_count,
                    max_simultaneous,
                )
                raise InvestigationConcurrencyException(
                    f"In-process maximum simultaneous investigations ({max_simultaneous}) reached. Please retry shortly."
                )
            InvestigationOrchestrator._active_investigations_count += 1

        try:
            return await self._execute_investigation_lifecycle(dataset_id, question, plan)
        finally:
            with InvestigationOrchestrator._active_investigations_lock:
                InvestigationOrchestrator._active_investigations_count = max(
                    0, InvestigationOrchestrator._active_investigations_count - 1
                )

    async def _execute_investigation_lifecycle(
        self,
        dataset_id: str,
        question: str,
        plan: Optional[InvestigationPlan] = None,
    ) -> InvestigationRecord:
        start_monotonic = time.monotonic()
        created_at = datetime.now(timezone.utc).isoformat()
        investigation_id = uuid.uuid4().hex
        max_duration = self.settings.MAX_INVESTIGATION_DURATION_SECONDS
        max_steps = self.settings.MAX_INVESTIGATION_STEPS

        # 1. Dataset existence verification
        metadata = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id)

        profile = self.metadata_store.get_profile(dataset_id)
        if not profile:
            raise DatasetNotFoundException(dataset_id)

        # 2. Plan acquisition & validation
        if plan is None:
            logger.info("Compiling investigation plan for dataset %s, question: '%s'", dataset_id, question)
            plan_response = await self.planner.generate_plan(dataset_id=dataset_id, question=question)
            plan = plan_response.plan

            if plan.requires_clarification:
                record = InvestigationRecord(
                    investigation_id=investigation_id,
                    dataset_id=dataset_id,
                    question=question,
                    status=InvestigationStatus.FAILED,
                    created_at=created_at,
                    completed_at=datetime.now(timezone.utc).isoformat(),
                    plan=plan,
                    step_records=[],
                    evidence=[],
                    findings=[],
                    report=None,
                    errors=[f"Clarification required: {plan.clarification.reason if plan.clarification else 'Ambiguous query'}"],
                    warnings=plan.warnings,
                )
                self.investigation_store.save(record)
                return record
        else:
            # Validate user-supplied plan
            validator = PlanValidator(columns=profile.columns, settings=self.settings)
            val_res = validator.validate_plan(plan)
            if not val_res.valid:
                raise InvestigationValidationException(f"Provided plan failed validation: {'; '.join(val_res.errors)}")

        # Enforce maximum steps per investigation
        if len(plan.steps) > max_steps:
            raise InvestigationValidationException(
                f"Plan exceeds maximum allowed steps ({len(plan.steps)} > {max_steps})."
            )

        # 3. Initialize and persist Running Investigation Record
        initial_record = InvestigationRecord(
            investigation_id=investigation_id,
            dataset_id=dataset_id,
            question=question,
            status=InvestigationStatus.RUNNING,
            created_at=created_at,
            plan=plan,
            step_records=[],
            evidence=[],
            findings=[],
            report=None,
            errors=[],
            warnings=[],
        )
        self.investigation_store.save(initial_record)

        # 4. Dependency Resolution & Ordering
        try:
            ordered_steps = DependencyResolver.resolve_execution_order(plan.steps)
        except Exception as e:
            initial_record.status = InvestigationStatus.FAILED
            initial_record.completed_at = datetime.now(timezone.utc).isoformat()
            initial_record.errors.append(f"Dependency error: {str(e)}")
            self.investigation_store.save(initial_record)
            return initial_record

        # 5. Step Execution Loop with Total Duration Enforcement
        context_manager = ExecutionContextManager()
        step_records: List[StepExecutionRecord] = []
        evidence_list: List[EvidenceRecord] = []
        completed_step_ids: Set[str] = set()
        failed_step_ids: Set[str] = set()
        timed_out = False

        for step in ordered_steps:
            # Cooperative deadline check before starting step
            elapsed = time.monotonic() - start_monotonic
            if elapsed >= max_duration:
                actual_duration_at_timeout = elapsed
                logger.warning(
                    "Investigation %s reached cooperative deadline (%.2fs elapsed >= %.2fs limit). Skipping step %s.",
                    investigation_id,
                    elapsed,
                    max_duration,
                    step.step_id,
                )
                timed_out = True
                timeout_rec = StepExecutionRecord(
                    step_id=step.step_id,
                    step_number=step.step_number,
                    operation_type=step.operation_type,
                    target_engine=step.target_engine,
                    status=StepExecutionStatus.SKIPPED,
                    parameters=step.parameters,
                    started_at=datetime.now(timezone.utc).isoformat(),
                    completed_at=datetime.now(timezone.utc).isoformat(),
                    duration_ms=0.0,
                    error_message=f"Investigation cooperative deadline reached ({round(actual_duration_at_timeout, 2)}s elapsed, limit {max_duration}s).",
                )
                step_records.append(timeout_rec)
                failed_step_ids.add(step.step_id)
                continue

            # Check if prerequisites succeeded
            if not DependencyResolver.can_step_execute(step, failed_step_ids, completed_step_ids):
                logger.warning("Skipping step %s because a prerequisite failed", step.step_id)
                skipped_rec = StepExecutionRecord(
                    step_id=step.step_id,
                    step_number=step.step_number,
                    operation_type=step.operation_type,
                    target_engine=step.target_engine,
                    status=StepExecutionStatus.SKIPPED,
                    parameters=step.parameters,
                    started_at=datetime.now(timezone.utc).isoformat(),
                    completed_at=datetime.now(timezone.utc).isoformat(),
                    duration_ms=0.0,
                    error_message=f"Prerequisite step(s) {step.depends_on} did not complete successfully.",
                )
                step_records.append(skipped_rec)
                failed_step_ids.add(step.step_id)
                continue

            # Execute step
            step_rec, engine_result = self.executor.execute_step(
                dataset_id=dataset_id,
                step=step,
                context_manager=context_manager,
            )
            step_records.append(step_rec)

            if step_rec.status == StepExecutionStatus.COMPLETED and engine_result is not None:
                completed_step_ids.add(step.step_id)
                # Collect evidence
                ev = EvidenceCollector.collect_evidence(
                    investigation_id=investigation_id,
                    step=step,
                    step_record=step_rec,
                    engine_result=engine_result,
                    dataset_id=dataset_id,
                )
                if ev:
                    evidence_list.append(ev)
                    step_rec.evidence_ids.append(ev.evidence_id)
                    # Pass bounded summary into context manager
                    context_manager.record_step_result(step.step_id, ev.result_summary)
            else:
                failed_step_ids.add(step.step_id)
                initial_record.warnings.append(f"Step '{step.step_id}' failed: {step_rec.error_message}")

            # Persist intermediate state so long-running investigations are inspectable
            interim_record = InvestigationRecord(
                investigation_id=investigation_id,
                dataset_id=dataset_id,
                question=question,
                status=InvestigationStatus.RUNNING,
                created_at=created_at,
                plan=plan,
                step_records=list(step_records),
                evidence=list(evidence_list),
                findings=[],
                report=None,
                errors=list(initial_record.errors),
                warnings=list(initial_record.warnings),
            )
            self.investigation_store.save(interim_record)

            # Re-check deadline post-step execution
            post_step_elapsed = time.monotonic() - start_monotonic
            if post_step_elapsed >= max_duration and not timed_out:
                timed_out = True
                logger.warning(
                    "Investigation %s completed step %s after %.2fs, reaching cooperative deadline (limit: %.2fs). Remaining steps will be skipped.",
                    investigation_id,
                    step.step_id,
                    post_step_elapsed,
                    max_duration,
                )

        total_elapsed = round(time.monotonic() - start_monotonic, 2)
        if timed_out:
            initial_record.errors.append(
                f"Investigation reached cooperative deadline after {total_elapsed} seconds of execution (limit: {max_duration}s). In-flight steps completed prior to check; remaining steps were safely skipped."
            )

        # 6. Finding Generation & Verification
        candidate_findings = FindingGenerator.generate_findings(evidence_list)
        verified_findings = FindingVerifier.verify_findings(
            findings=candidate_findings,
            evidence_list=evidence_list,
            investigation_id=investigation_id,
        )

        # 7. Determine Final Investigation Status
        if len(completed_step_ids) == len(ordered_steps) and len(ordered_steps) > 0:
            final_status = InvestigationStatus.COMPLETED
        elif len(completed_step_ids) > 0:
            final_status = InvestigationStatus.PARTIALLY_COMPLETED
        else:
            final_status = InvestigationStatus.FAILED

        # 8. Report Compilation
        report = await self.report_builder.build_report(
            investigation_id=investigation_id,
            dataset_metadata=metadata,
            question=question,
            plan=plan,
            step_records=step_records,
            evidence_list=evidence_list,
            findings=verified_findings,
        )

        completed_at = datetime.now(timezone.utc).isoformat()

        final_record = InvestigationRecord(
            investigation_id=investigation_id,
            dataset_id=dataset_id,
            question=question,
            status=final_status,
            created_at=created_at,
            completed_at=completed_at,
            plan=plan,
            step_records=step_records,
            evidence=evidence_list,
            findings=verified_findings,
            report=report,
            errors=initial_record.errors,
            warnings=initial_record.warnings,
        )

        # 9. Final Persistence
        self.investigation_store.save(final_record)
        return final_record

    def get_investigation(self, investigation_id: str) -> InvestigationRecord:
        """Retrieve stored investigation record."""
        record = self.investigation_store.get(investigation_id)
        if not record:
            raise InvestigationNotFoundException(investigation_id)
        return record

    def list_investigations_for_dataset(self, dataset_id: str) -> List[InvestigationRecord]:
        """List all investigations for a dataset."""
        if not self.metadata_store.exists(dataset_id):
            raise DatasetNotFoundException(dataset_id)
        return self.investigation_store.list_by_dataset(dataset_id)
