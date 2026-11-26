"""Investigation report builder compiling evidence-backed reports with deterministic fallback and narrative verification."""

from datetime import datetime, timezone
import json
import re
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple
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
Your task is to write a concise, professional executive summary narrative for an analytical investigation report based STRICTLY on the provided verified findings.

STRICT CONSTRAINTS:
1. Every claim in your narrative must reference the exact finding ID that supports it in square brackets, e.g. [finding_id].
2. Do NOT invent, hallucinate, round, or alter any numerical figures, percentages, counts, or dates.
3. Every numerical figure or comparison period you mention MUST appear verbatim in the referenced verified finding description or title.
4. Do NOT introduce new metrics, new dimensions, new columns, or new calculations not in the verified findings.
5. NEVER assert causal claims (e.g. "caused", "drove", "led to", "due to") from correlational or observational findings.
6. Do NOT attempt to alter or override finding verification statuses.
7. Return your response as a JSON object with two fields:
   "narrative": A coherent executive summary paragraph referencing [finding_id] for each claim.
   "referenced_finding_ids": A list of finding ID strings referenced in the narrative.
"""

CAUSAL_WORDS_REGEX = re.compile(
    r"\b(caused|causing|causes|drives|driven by|leads to|leading to|resulting from|due to|because of)\b",
    re.IGNORECASE,
)


class NarrativeValidator:
    """Deterministic validator for LLM-generated report narratives."""

    @staticmethod
    def extract_numbers(text: str) -> Set[str]:
        """Extract all numerical tokens (integers, floats, percentages) from text."""
        # Matches numbers like 10, 10.5, 23.4%, 1,000, 2026-09
        raw_tokens = re.findall(r"\b\d+(?:[.,]\d+)*(?:%)?\b", text)
        clean = set()
        for tok in raw_tokens:
            tok_norm = tok.replace(",", "").rstrip("%")
            clean.add(tok_norm)
            # Also keep with % if original had %
            if "%" in tok:
                clean.add(tok_norm + "%")
        return clean

    @classmethod
    def validate_narrative(
        cls,
        narrative_text: str,
        referenced_ids: List[str],
        verified_findings: List[FindingRecord],
    ) -> Tuple[bool, List[str]]:
        """Validate that narrative contains no invented numbers, nonexistent finding IDs, or causal overstatements."""
        errors: List[str] = []
        valid_finding_map = {f.finding_id: f for f in verified_findings}

        # 1. Non-empty check
        if not narrative_text or len(narrative_text.strip()) < 20:
            errors.append("Narrative is empty or trivially short.")
            return False, errors

        # 2. Check referenced finding IDs existence
        if not referenced_ids and verified_findings:
            # Also search for IDs directly in the text in case JSON list was empty
            found_in_text = [fid for fid in valid_finding_map if fid in narrative_text]
            if not found_in_text:
                errors.append("Narrative does not reference any verified finding IDs.")
            referenced_ids = found_in_text

        for fid in referenced_ids:
            if fid not in valid_finding_map:
                errors.append(f"Narrative references nonexistent or unverified finding ID '{fid}'.")

        if errors:
            return False, errors

        # 3. Restrict available ground truth numbers to referenced findings
        ground_truth_numbers: Set[str] = set()
        ground_truth_text = ""
        correlational_ids: Set[str] = set()

        for fid in referenced_ids:
            f = valid_finding_map[fid]
            f_text = f"{f.title} {f.description}"
            ground_truth_text += f" {f_text}"
            ground_truth_numbers.update(cls.extract_numbers(f_text))
            if f.category in (FindingCategory.STATISTICAL_RELATIONSHIP, FindingCategory.CLUSTER_PROFILE):
                correlational_ids.add(fid)

        # 4. Invented numbers / altered percentages check
        narrative_numbers = cls.extract_numbers(narrative_text)
        # Filter out numbers that represent finding IDs or harmless list markers (1., 2.)
        for num in narrative_numbers:
            # Check if this number appears in any referenced finding text or is a common narrative artifact
            if num not in ground_truth_numbers:
                # Disallow invented numerical claims
                errors.append(f"Narrative contains invented or altered numerical claim: '{num}'.")

        # 5. Causal statement check on non-experimental/correlational findings
        if correlational_ids:
            if CAUSAL_WORDS_REGEX.search(narrative_text):
                errors.append("Narrative contains unsupported causal assertions for correlational/observational findings.")

        return len(errors) == 0, errors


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
                lines.append(f"{idx}. [{f.finding_id}] {f.title} — {f.description}")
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
        """Attempt LLM narrative refinement using Groq API with strict grounding and validation."""
        if not self.groq_client or not self.groq_client.api_key or not verified_findings:
            return None

        findings_text = "\n".join(
            [f"- ID: {f.finding_id} | Category: {f.category.value} | Title: {f.title} | Description: {f.description}" for f in verified_findings]
        )
        user_prompt = (
            f"User Question: \"{question}\"\n\n"
            f"Verified Empirical Findings (ONLY use these):\n{findings_text}\n\n"
            f"Provide your output as a JSON object with 'narrative' and 'referenced_finding_ids'."
        )

        messages = [
            {"role": "system", "content": REPORT_SYNTHESIS_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        try:
            res: LLMResult = await self.groq_client.generate(messages=messages, temperature=0.0)
            if not res.content:
                return None

            content = res.content.strip()
            # Clean markdown code blocks if present
            if content.startswith("```"):
                lines = content.splitlines()
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                content = "\n".join(lines).strip()

            narrative_text = ""
            referenced_ids = []

            try:
                parsed = json.loads(content)
                if isinstance(parsed, dict):
                    narrative_text = str(parsed.get("narrative", "")).strip()
                    raw_ids = parsed.get("referenced_finding_ids", [])
                    if isinstance(raw_ids, list):
                        referenced_ids = [str(i) for i in raw_ids]
            except Exception:
                # Raw text fallback attempt: search for IDs in text
                narrative_text = content
                referenced_ids = [f.finding_id for f in verified_findings if f.finding_id in content]

            # Deterministic Narrative Validation against verified findings
            is_valid, validation_errors = NarrativeValidator.validate_narrative(
                narrative_text=narrative_text,
                referenced_ids=referenced_ids,
                verified_findings=verified_findings,
            )

            if is_valid:
                logger.info("LLM-generated executive summary passed verification against verified findings.")
                return narrative_text
            else:
                logger.warning(
                    "LLM narrative validation failed (%s); discarding and using deterministic template.",
                    "; ".join(validation_errors),
                )
                return None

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
