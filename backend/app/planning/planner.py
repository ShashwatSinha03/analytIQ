"""Investigation planner orchestrating dataset context, intent analysis, semantic mapping, and validation."""

import logging
import uuid
from typing import Any, Dict, List, Optional
from app.core.config import Settings, get_settings
from app.core.exceptions import (
    DatasetNotFoundException,
    LLMParseException,
)
from app.ingestion.metadata_store import LocalMetadataStore
from app.llm.client import GroqClient, LLMResult
from app.planning.context_builder import DatasetContextBuilder
from app.planning.intent import IntentClassifier
from app.planning.prompts import PLANNING_SYSTEM_PROMPT
from app.planning.semantic_mapper import SemanticMapper
from app.planning.validator import PlanValidator
from app.schemas.dataset import DatasetMetadata
from app.schemas.planning import (
    ExecutionEngine,
    IntentCategory,
    InvestigationPlan,
    LLMMetadata,
    PlanClarification,
    PlanOperationType,
    PlanStep,
    PlanningResponse,
    SemanticColumnMapping,
)
from app.schemas.profiling import DatasetProfile

logger = logging.getLogger(__name__)


class InvestigationPlanner:
    """Orchestrates natural language analytical question understanding and plan generation."""

    def __init__(
        self,
        metadata_store: Optional[LocalMetadataStore] = None,
        groq_client: Optional[GroqClient] = None,
        settings: Optional[Settings] = None,
    ):
        self.settings = settings or get_settings()
        self.metadata_store = metadata_store or LocalMetadataStore(self.settings.METADATA_STORAGE_DIR)
        self.groq_client = groq_client or GroqClient(self.settings)
        self.context_builder = DatasetContextBuilder(self.settings)
        self.intent_classifier = IntentClassifier(self.groq_client)

    async def generate_plan(
        self,
        dataset_id: str,
        question: str,
    ) -> PlanningResponse:
        """Process an analytical question and produce a structured, validated investigation plan."""
        # 1. Dataset existence and metadata loading
        metadata: Optional[DatasetMetadata] = self.metadata_store.get_metadata(dataset_id)
        if not metadata:
            raise DatasetNotFoundException(dataset_id)

        profile: Optional[DatasetProfile] = self.metadata_store.get_profile(dataset_id)
        if not profile:
            raise DatasetNotFoundException(dataset_id)

        # 2. Build dataset context
        context_prompt = self.context_builder.build_context_prompt(metadata, profile)

        # 3. Classify intent and extract entities
        intent_result = await self.intent_classifier.classify_intent(question, context_prompt)

        # 4. Semantic Column Mapping
        mapper = SemanticMapper(profile.columns)
        mapped_metrics: List[SemanticColumnMapping] = []
        for term in intent_result.metrics:
            mapped_metrics.append(mapper.map_term(term))

        mapped_dimensions: List[SemanticColumnMapping] = []
        for term in intent_result.dimensions:
            mapped_dimensions.append(mapper.map_term(term))

        # Check if column mappings introduced ambiguity
        ambiguous_mappings = [m for m in mapped_metrics + mapped_dimensions if m.is_ambiguous]
        requires_clarification = intent_result.clarification.required or len(ambiguous_mappings) > 0

        clarification = intent_result.clarification
        if ambiguous_mappings and not clarification.required:
            ambig_reasons = [m.reasoning for m in ambiguous_mappings]
            all_candidates: List[str] = []
            for m in ambiguous_mappings:
                all_candidates.extend(m.candidate_columns)

            clarification = PlanClarification(
                required=True,
                reason="; ".join(ambig_reasons),
                candidate_interpretations=[f"Use column '{c}'" for c in dict.fromkeys(all_candidates)],
                clarification_question=f"Which specific column did you mean for '{ambiguous_mappings[0].user_term}'? Available options: {', '.join(ambiguous_mappings[0].candidate_columns)}",
            )

        llm_metadata = intent_result.llm_metadata

        # 5. Generate or assemble investigation plan
        plan_id = uuid.uuid4().hex

        # If question requires clarification, return a structured clarification plan immediately
        if requires_clarification or intent_result.primary_intent == IntentCategory.UNSUPPORTED_OR_AMBIGUOUS:
            plan = InvestigationPlan(
                plan_id=plan_id,
                dataset_id=dataset_id,
                original_question=question,
                intent=intent_result.primary_intent,
                confidence=min(intent_result.confidence, 0.5),
                requires_clarification=True,
                clarification=clarification,
                mapped_metrics=mapped_metrics,
                mapped_dimensions=mapped_dimensions,
                filters=intent_result.filters,
                time_range=None,
                analytical_operations=intent_result.relevant_capabilities,
                required_execution_engines=[ExecutionEngine.DUCKDB],
                steps=[],
                expected_outputs=["Clarification required from user before plan can be formulated."],
                assumptions=["Question contains ambiguous terms or is under-specified."],
                warnings=["Cannot formulate definitive steps until user clarifies intended columns or scope."],
                limitations=["Automated execution halted pending clarification."],
            )
        else:
            # Generate multi-step plan via LLM planning prompt
            plan_prompt_input = (
                f"Dataset Context:\n{context_prompt}\n\n"
                f"User Question: \"{question}\"\n"
                f"Detected Primary Intent: {intent_result.primary_intent.value}\n"
                f"Mapped Metrics: {[(m.user_term, m.mapped_column) for m in mapped_metrics if m.mapped_column]}\n"
                f"Mapped Dimensions: {[(d.user_term, d.mapped_column) for d in mapped_dimensions if d.mapped_column]}\n"
                f"Time References: {intent_result.time_references}\n"
                f"Filters Extracted: {intent_result.filters}\n"
            )

            messages = [
                {"role": "system", "content": PLANNING_SYSTEM_PROMPT},
                {"role": "user", "content": plan_prompt_input},
            ]

            plan_result: LLMResult = await self.groq_client.generate(
                messages=messages,
                temperature=0.0,
                response_format={"type": "json_object"},
            )

            # Combine token telemetry
            if llm_metadata and plan_result.metadata:
                combined_prompt = (llm_metadata.prompt_tokens or 0) + (plan_result.metadata.prompt_tokens or 0)
                combined_completion = (llm_metadata.completion_tokens or 0) + (plan_result.metadata.completion_tokens or 0)
                combined_total = (llm_metadata.total_tokens or 0) + (plan_result.metadata.total_tokens or 0)
                combined_latency = round((llm_metadata.latency_seconds or 0.0) + (plan_result.metadata.latency_seconds or 0.0), 3)
                llm_metadata = LLMMetadata(
                    model=plan_result.metadata.model,
                    prompt_tokens=combined_prompt,
                    completion_tokens=combined_completion,
                    total_tokens=combined_total,
                    latency_seconds=combined_latency,
                )

            data = plan_result.parsed_json or {}
            raw_steps = data.get("steps", [])
            steps: List[PlanStep] = []

            for s in raw_steps:
                try:
                    op_type = PlanOperationType(s.get("operation_type", "aggregate"))
                except ValueError:
                    op_type = PlanOperationType.AGGREGATE

                try:
                    engine = ExecutionEngine(s.get("target_engine", "duckdb"))
                except ValueError:
                    engine = ExecutionEngine.DUCKDB

                steps.append(
                    PlanStep(
                        step_number=int(s.get("step_number", len(steps) + 1)),
                        step_id=str(s.get("step_id", f"step_{len(steps) + 1}")),
                        description=str(s.get("description", "")),
                        operation_type=op_type,
                        target_engine=engine,
                        parameters=s.get("parameters", {}),
                        depends_on=s.get("depends_on", []),
                        expected_output=str(s.get("expected_output", "")),
                    )
                )

            # Engines
            raw_engines = data.get("required_execution_engines", ["duckdb"])
            engines: List[ExecutionEngine] = []
            for e in raw_engines:
                try:
                    engines.append(ExecutionEngine(e))
                except ValueError:
                    pass
            if not engines:
                engines = [ExecutionEngine.DUCKDB]

            plan = InvestigationPlan(
                plan_id=plan_id,
                dataset_id=dataset_id,
                original_question=question,
                intent=intent_result.primary_intent,
                confidence=intent_result.confidence,
                requires_clarification=False,
                clarification=None,
                mapped_metrics=mapped_metrics,
                mapped_dimensions=mapped_dimensions,
                filters=intent_result.filters,
                time_range=data.get("time_range"),
                analytical_operations=data.get("analytical_operations", intent_result.relevant_capabilities),
                required_execution_engines=engines,
                steps=steps,
                expected_outputs=data.get("expected_outputs", []),
                assumptions=data.get("assumptions", []),
                warnings=data.get("warnings", []),
                limitations=data.get("limitations", []),
            )

        # 6. Deterministic Validation
        validator = PlanValidator(profile.columns, self.settings)
        validation_result = validator.validate_plan(plan)

        return PlanningResponse(
            success=True,
            dataset_id=dataset_id,
            question=question,
            plan=plan,
            validation=validation_result,
            execution_status="not_executed",
            llm_metadata=llm_metadata,
        )
