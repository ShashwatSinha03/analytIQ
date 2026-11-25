"""Investigation report builder compiling evidence-backed reports with deterministic fallback."""

from datetime import datetime, timezone
import uuid
from typing import Any, Dict, List, Optional
from app.core.logging import get_logger
from app.llm.client import GroqClient, LLMResult
from app.schemas.dataset import DatasetMetadata
from app.schemas.investigation import (
    EvidenceRecord,
    FindingCategory,
    FindingRecord,
    InvestigationReport,
    StepExecutionRecord,
    StepExecutionStatus,
    VerificationStatus,
)
from app.schemas.planning import InvestigationPlan

logger = get_logger(__name__)

REPORT_SYNTHESIS_SYSTEM_PROMPT = """You are the Lead Scientific Data Investigator for AnalytIQ.
Your task is to write a concise, professional executive summary narrative for an analytical investigation report based STRICTLY on the provided verified findings and empirical evidence.

STRICT CONSTRAINTS:
1. Do NOT invent, hallucinate, or alter any numerical figures or statistics.
2. Every claim in your narrative must be directly supported by the verified findings provided.
3. NEVER claim causation from correlation alone.
4. Clearly distinguish verified observations from hypotheses.
5. If some planned steps failed or were skipped, honestly disclose what could not be determined.
6. Keep the summary focused, professional, and under 250 words.
"""


class ReportBuilder:
    """Builds structured, verified investigation reports with deterministic templates and optional LLM narrative."""

    def __init__(self, groq_client: Optional[GroqClient] = None):
        self.groq_client = groq_client

    def _build_deterministic_executive_summary(
        self,
        question: str,
        verified_findings: List[FindingRecord],
        failed_steps: List[StepExecutionRecord],
    ) -> str:
        """Construct deterministic narrative summary from verified findings."""
        lines = [f"Investigation into query: '{question}'."]

        if verified_findings:
            lines.append("Key empirical findings:")
            for idx, f in enumerate(verified_findings[:5], start=1):
                lines.append(f"{idx}. {f.title} — {f.description}")
        else:
            lines.append("No definitive empirical findings could be confirmed from executed steps.")

        if failed_steps:
            lines.append(f"Notice: {len(failed_steps)} step(s) failed or were skipped during execution.")

        return " ".join(lines)

    async def _generate_llm_executive_summary(
        self,
        question: str,
        verified_findings: List[FindingRecord],
        evidence_list: List[EvidenceRecord],
    ) -> Optional[str]:
        """Attempt LLM narrative refinement using Groq API with strict grounding."""
        if not self.groq_client or not self.groq_client.api_key:
            return None

        findings_text = "\n".join(
            [f"- [{f.category.value}] {f.title}: {f.description}" for f in verified_findings]
        )
        user_prompt = (
            f"User Question: \"{question}\"\n\n"
            f"Verified Empirical Findings:\n{findings_text or 'None'}\n\n"
            f"Total Evidence Points: {len(evidence_list)}\n"
        )

        messages = [
            {"role": "system", "content": REPORT_SYNTHESIS_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        try:
            res: LLMResult = await self.groq_client.generate(messages=messages, temperature=0.0)
            if res.content and len(res.content.strip()) > 20:
                return res.content.strip()
        except Exception as e:
            logger.warning("Groq narrative generation failed (falling back to deterministic template): %s", e)

        return None

    async def build_report(
        self,
        investigation_id: str,
        dataset_metadata: DatasetMetadata,
        question: str,
        plan: InvestigationPlan,
        step_records: List[StepExecutionRecord],
        evidence_list: List[EvidenceRecord],
        findings: List[FindingRecord],
    ) -> InvestigationReport:
        """Compile comprehensive, verified investigation report."""
        report_id = uuid.uuid4().hex
        generated_at = datetime.now(timezone.utc).isoformat()

        # Filter verified / partially verified findings for reporting
        accepted_findings = [
            f for f in findings if f.verification_status in (VerificationStatus.VERIFIED, VerificationStatus.PARTIALLY_VERIFIED)
        ]

        failed_steps = [s for s in step_records if s.status in (StepExecutionStatus.FAILED, StepExecutionStatus.SKIPPED)]
        completed_steps = [s for s in step_records if s.status == StepExecutionStatus.COMPLETED]

        # 1. Executive Summary (LLM with deterministic fallback)
        executive_summary = await self._generate_llm_executive_summary(question, accepted_findings, evidence_list)
        if not executive_summary:
            executive_summary = self._build_deterministic_executive_summary(question, accepted_findings, failed_steps)

        # 2. Methodology
        methodology = [
            f"Target dataset: {dataset_metadata.original_filename} ({dataset_metadata.row_count} rows, {dataset_metadata.column_count} columns).",
            f"Analytical intent: {plan.intent.value}.",
            f"Execution engines utilized: {', '.join([e.value for e in plan.required_execution_engines])}.",
            f"Total planned steps: {len(plan.steps)}; completed: {len(completed_steps)}; failed/skipped: {len(failed_steps)}.",
        ]

        # 3. Statistical observations
        stat_observations = []
        anomalies_patterns = []
        for f in accepted_findings:
            if f.category in (FindingCategory.ANOMALY, FindingCategory.CLUSTER_PROFILE):
                anomalies_patterns.append(f"{f.title}: {f.description}")
            else:
                stat_observations.append(f"{f.title}: {f.description}")

        # 4. Limitations and assumptions
        limitations_and_assumptions = []
        for a in plan.assumptions:
            limitations_and_assumptions.append(f"[{a.category.value}] {a.statement}")
        for f in accepted_findings:
            for lim in f.limitations:
                if lim not in limitations_and_assumptions:
                    limitations_and_assumptions.append(lim)

        # 5. Unanswered questions
        unanswered_questions = []
        if failed_steps:
            for s in failed_steps:
                unanswered_questions.append(
                    f"Step '{s.step_id}' ({s.operation_type.value}) could not complete: {s.error_message or 'Skipped due to failed prerequisite'}."
                )
        if any(f.category == FindingCategory.STATISTICAL_RELATIONSHIP for f in accepted_findings):
            unanswered_questions.append(
                "Mechanistic causal drivers cannot be established without prospective experimental intervention or unobserved confounding data."
            )

        # 6. Execution summary
        total_duration = sum([s.duration_ms or 0.0 for s in step_records])
        execution_summary = {
            "total_steps": len(step_records),
            "completed_steps": len(completed_steps),
            "failed_steps": len([s for s in step_records if s.status == StepExecutionStatus.FAILED]),
            "skipped_steps": len([s for s in step_records if s.status == StepExecutionStatus.SKIPPED]),
            "total_execution_duration_ms": round(total_duration, 2),
            "evidence_count": len(evidence_list),
            "findings_count": len(accepted_findings),
        }

        overview = {
            "investigation_id": investigation_id,
            "dataset_id": dataset_metadata.dataset_id,
            "filename": dataset_metadata.original_filename,
            "plan_id": plan.plan_id,
            "intent": plan.intent.value,
        }

        return InvestigationReport(
            report_id=report_id,
            investigation_id=investigation_id,
            dataset_id=dataset_metadata.dataset_id,
            dataset_filename=dataset_metadata.original_filename,
            original_question=question,
            generated_at=generated_at,
            executive_summary=executive_summary,
            investigation_overview=overview,
            methodology=methodology,
            key_findings=accepted_findings,
            supporting_evidence=evidence_list,
            statistical_observations=stat_observations,
            anomalies_and_patterns=anomalies_patterns,
            limitations_and_assumptions=limitations_and_assumptions,
            unanswered_questions=unanswered_questions,
            execution_summary=execution_summary,
        )
