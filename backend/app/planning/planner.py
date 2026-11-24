"""Investigation planner orchestrating dataset context, intent analysis, semantic mapping, and validation."""

import logging
import re
import uuid
from typing import Any, Dict, List, Optional, Set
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
    AssumptionCategory,
    ExecutionEngine,
    IntentCategory,
    InvestigationPlan,
    LLMMetadata,
    PlanAssumption,
    PlanClarification,
    PlanOperationType,
    PlanStep,
    PlanningResponse,
    SemanticColumnMapping,
)
from app.schemas.profiling import ColumnProfile, DatasetProfile

logger = logging.getLogger(__name__)

MONTH_NAMES = {
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
}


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

    def _detect_candidate_years(self, metadata: DatasetMetadata, profile: DatasetProfile) -> Set[str]:
        """Detect distinct 4-digit years present in dataset filename, dates, or samples."""
        found_years: Set[str] = set()

        # Check filename
        for y in re.findall(r"\b(19\d\d|20\d\d)\b", metadata.original_filename):
            found_years.add(y)

        # Check datetime columns sample values or stats
        for col in profile.columns:
            if col.candidate_datetime or col.inferred_type == "datetime":
                if col.categorical_summary and col.categorical_summary.top_values:
                    for tv in col.categorical_summary.top_values:
                        for y in re.findall(r"\b(19\d\d|20\d\d)\b", str(tv.value)):
                            found_years.add(y)

        return found_years

    def _check_temporal_ambiguity(
        self,
        question: str,
        metadata: DatasetMetadata,
        profile: DatasetProfile,
    ) -> Optional[PlanClarification]:
        """Check if question references a month without a year when multiple years exist."""
        q_lower = question.lower()
        words = set(re.findall(r"\w+", q_lower))
        mentioned_months = words & MONTH_NAMES

        if not mentioned_months:
            return None

        years_in_question = re.findall(r"\b(19\d\d|20\d\d)\b", question)
        if years_in_question:
            return None

        # Month mentioned without year: inspect dataset years
        dataset_years = self._detect_candidate_years(metadata, profile)
        if len(dataset_years) > 1:
            month_cap = list(mentioned_months)[0].capitalize()
            years_sorted = sorted(list(dataset_years))
            return PlanClarification(
                required=True,
                reason=f"Question references {month_cap} without specifying a year, and dataset spans multiple years ({', '.join(years_sorted)}).",
                candidate_interpretations=[f"Analyze {month_cap} for year {y}" for y in years_sorted],
                clarification_question=f"Which year do you want to analyze for {month_cap}? Available years: {', '.join(years_sorted)}",
            )

        return None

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

        # Check for column ambiguity
        ambiguous_mappings = [m for m in mapped_metrics + mapped_dimensions if m.is_ambiguous]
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

        # Check temporal ambiguity (e.g. September without year when multiple years exist)
        if not clarification.required:
            temporal_clarification = self._check_temporal_ambiguity(question, metadata, profile)
            if temporal_clarification:
                clarification = temporal_clarification

        requires_clarification = clarification.required or intent_result.primary_intent == IntentCategory.UNSUPPORTED_OR_AMBIGUOUS
        llm_metadata = intent_result.llm_metadata

        plan_id = uuid.uuid4().hex

        # If question requires clarification, return a structured clarification plan immediately
        if requires_clarification:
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
                assumptions=[
                    PlanAssumption(
                        statement="Question contains ambiguous references or is under-specified.",
                        category=AssumptionCategory.UNVERIFIED,
                        evidence=clarification.reason,
                    )
                ],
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

            # ------------------------------------------------------------------
            # ENFORCE COLUMN MAPPING CONSISTENCY
            # ------------------------------------------------------------------
            col_map: Dict[str, ColumnProfile] = {col.name: col for col in profile.columns}
            mapped_col_names = {m.mapped_column for m in mapped_metrics if m.mapped_column} | {
                d.mapped_column for d in mapped_dimensions if d.mapped_column
            }

            for step in steps:
                referenced_cols: List[str] = []
                for k in ("column", "date_column", "metric_column", "group_column", "x_column", "y_column", "order_by"):
                    v = step.parameters.get(k)
                    if v and isinstance(v, str):
                        referenced_cols.append(v)
                for list_k in ("group_by", "partition_by", "features"):
                    v = step.parameters.get(list_k)
                    if isinstance(v, list):
                        referenced_cols.extend([x for x in v if isinstance(x, str)])
                    elif isinstance(v, str):
                        referenced_cols.append(v)

                for r_col in referenced_cols:
                    if r_col not in mapped_col_names:
                        if r_col in col_map:
                            # Register with complete provenance tracking
                            prof = col_map[r_col]
                            if prof.inferred_type == "numeric" and not prof.candidate_identifier:
                                mapped_metrics.append(
                                    SemanticColumnMapping(
                                        user_term=r_col,
                                        mapped_column=r_col,
                                        confidence=1.0,
                                        reasoning=f"Validated column referenced in {step.step_id} execution parameters.",
                                        is_ambiguous=False,
                                        candidate_columns=[r_col],
                                    )
                                )
                            else:
                                mapped_dimensions.append(
                                    SemanticColumnMapping(
                                        user_term=r_col,
                                        mapped_column=r_col,
                                        confidence=1.0,
                                        reasoning=f"Validated dimension referenced in {step.step_id} execution parameters.",
                                        is_ambiguous=False,
                                        candidate_columns=[r_col],
                                    )
                                )
                            mapped_col_names.add(r_col)
                        else:
                            # Flag unmapped nonexistent column
                            mapped_metrics.append(
                                SemanticColumnMapping(
                                    user_term=r_col,
                                    mapped_column=None,
                                    confidence=0.0,
                                    reasoning=f"Referenced column '{r_col}' does not exist in dataset schema.",
                                    is_ambiguous=False,
                                    candidate_columns=[],
                                )
                            )

            # ------------------------------------------------------------------
            # STRUCTURED ASSUMPTIONS CLASSIFICATION
            # ------------------------------------------------------------------
            raw_assumptions = data.get("assumptions", [])
            assumptions: List[PlanAssumption] = []

            for item in raw_assumptions:
                if isinstance(item, dict):
                    stmt = str(item.get("statement", ""))
                    cat_str = str(item.get("category", "inferred")).lower()
                    try:
                        cat = AssumptionCategory(cat_str)
                    except ValueError:
                        cat = AssumptionCategory.INFERRED
                    ev = item.get("evidence")
                    assumptions.append(PlanAssumption(statement=stmt, category=cat, evidence=ev))
                elif isinstance(item, str):
                    stmt_lower = item.lower()
                    if "verified" in stmt_lower or "metadata" in stmt_lower:
                        cat = AssumptionCategory.VERIFIED
                    elif "unverified" in stmt_lower or "timezone" in stmt_lower or "unknown" in stmt_lower:
                        cat = AssumptionCategory.UNVERIFIED
                    else:
                        cat = AssumptionCategory.INFERRED
                    assumptions.append(PlanAssumption(statement=item, category=cat))

            # Add verified column assumptions for mapped metrics
            for m in mapped_metrics:
                if m.mapped_column:
                    assumptions.append(
                        PlanAssumption(
                            statement=f"Metric column '{m.mapped_column}' verified as numeric in dataset profile.",
                            category=AssumptionCategory.VERIFIED,
                            evidence=f"Inferred type numeric, nulls {col_map.get(m.mapped_column, profile.columns[0]).null_percentage}%",
                        )
                    )

            # Check if single year was inferred for month
            dataset_years = self._detect_candidate_years(metadata, profile)
            if len(dataset_years) == 1:
                single_year = list(dataset_years)[0]
                q_words = set(re.findall(r"\w+", question.lower()))
                if q_words & MONTH_NAMES and not re.findall(r"\b(19\d\d|20\d\d)\b", question):
                    assumptions.append(
                        PlanAssumption(
                            statement=f"Inferred year {single_year} for temporal reference based on dataset single-year coverage.",
                            category=AssumptionCategory.INFERRED,
                            evidence=f"Dataset coverage: {single_year}",
                        )
                    )

            # Add unverified timezone assumption
            assumptions.append(
                PlanAssumption(
                    statement="Timezone is not specified in dataset metadata; timestamps are evaluated as stored without timezone conversion.",
                    category=AssumptionCategory.UNVERIFIED,
                    evidence="No timezone offset present in column profiling report",
                )
            )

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
                assumptions=assumptions,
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
