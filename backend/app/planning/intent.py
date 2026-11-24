"""Analytical intent understanding and entity extraction module."""

import logging
from typing import Any, Dict, List, Optional
from app.core.exceptions import LLMParseException
from app.llm.client import GroqClient, LLMResult
from app.planning.prompts import INTENT_EXTRACTION_SYSTEM_PROMPT
from app.schemas.planning import (
    ExpectedOutputType,
    IntentCategory,
    LLMMetadata,
    PlanClarification,
)

logger = logging.getLogger(__name__)


class IntentAnalysisResult:
    """Structured result of intent classification and entity extraction."""

    def __init__(
        self,
        primary_intent: IntentCategory,
        confidence: float,
        metrics: List[str],
        dimensions: List[str],
        time_references: List[str],
        filters: List[Dict[str, Any]],
        comparison_requirements: Optional[str],
        expected_output_type: ExpectedOutputType,
        relevant_capabilities: List[str],
        clarification: PlanClarification,
        llm_metadata: Optional[LLMMetadata] = None,
    ):
        self.primary_intent = primary_intent
        self.confidence = confidence
        self.metrics = metrics
        self.dimensions = dimensions
        self.time_references = time_references
        self.filters = filters
        self.comparison_requirements = comparison_requirements
        self.expected_output_type = expected_output_type
        self.relevant_capabilities = relevant_capabilities
        self.clarification = clarification
        self.llm_metadata = llm_metadata


class IntentClassifier:
    """Classifies user analytical question into structured analytical intents using LLM."""

    def __init__(self, groq_client: Optional[GroqClient] = None):
        self.groq_client = groq_client or GroqClient()

    async def classify_intent(
        self,
        question: str,
        dataset_context_prompt: str,
    ) -> IntentAnalysisResult:
        """Call Groq API with structured JSON output to analyze intent and extract entities."""
        user_message = (
            f"Dataset Context:\n{dataset_context_prompt}\n\n"
            f"User Question:\n\"{question}\""
        )

        messages = [
            {"role": "system", "content": INTENT_EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]

        result: LLMResult = await self.groq_client.generate(
            messages=messages,
            temperature=0.0,
            response_format={"type": "json_object"},
        )

        data = result.parsed_json or {}
        if not data:
            raise LLMParseException("Intent extraction returned empty or non-JSON response.")

        # Parse primary intent with fallback
        intent_str = data.get("primary_intent", "unsupported_or_ambiguous")
        try:
            primary_intent = IntentCategory(intent_str)
        except ValueError:
            logger.warning("Unrecognized primary_intent '%s', defaulting to unsupported_or_ambiguous", intent_str)
            primary_intent = IntentCategory.UNSUPPORTED_OR_AMBIGUOUS

        # Parse expected output type with fallback
        output_str = data.get("expected_output_type", "table")
        try:
            expected_output_type = ExpectedOutputType(output_str)
        except ValueError:
            expected_output_type = ExpectedOutputType.TABLE

        confidence = float(data.get("confidence", 0.8))
        confidence = min(max(confidence, 0.0), 1.0)

        is_ambiguous = bool(data.get("is_ambiguous", False))
        ambiguity_reason = data.get("ambiguity_reason")
        candidate_interpretations = data.get("candidate_interpretations", [])
        clarification_question = data.get("clarification_question")

        clarification = PlanClarification(
            required=is_ambiguous or (primary_intent == IntentCategory.UNSUPPORTED_OR_AMBIGUOUS),
            reason=ambiguity_reason,
            candidate_interpretations=candidate_interpretations if isinstance(candidate_interpretations, list) else [],
            clarification_question=clarification_question,
        )

        metrics = data.get("metrics", [])
        if not isinstance(metrics, list):
            metrics = [str(metrics)]

        dimensions = data.get("dimensions", [])
        if not isinstance(dimensions, list):
            dimensions = [str(dimensions)]

        time_references = data.get("time_references", [])
        if not isinstance(time_references, list):
            time_references = [str(time_references)]

        filters = data.get("filters", [])
        if not isinstance(filters, list):
            filters = []

        comparison_reqs = data.get("comparison_requirements")
        capabilities = data.get("relevant_capabilities", [])
        if not isinstance(capabilities, list):
            capabilities = []

        return IntentAnalysisResult(
            primary_intent=primary_intent,
            confidence=confidence,
            metrics=[str(m) for m in metrics],
            dimensions=[str(d) for d in dimensions],
            time_references=[str(t) for t in time_references],
            filters=filters,
            comparison_requirements=comparison_reqs,
            expected_output_type=expected_output_type,
            relevant_capabilities=[str(c) for c in capabilities],
            clarification=clarification,
            llm_metadata=result.metadata,
        )
