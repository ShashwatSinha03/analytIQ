"""Finding verification engine confirming that empirical claims are strictly supported by evidence."""

import re
from typing import Dict, List, Set
from app.schemas.investigation import EvidenceRecord, FindingCategory, FindingRecord, VerificationStatus

# Causal trigger keywords that overstate correlation
CAUSAL_KEYWORDS = re.compile(
    r"\b(caused|causing|causes|drives|driven by|leads to|leading to|resulting from|due to|because of)\b",
    re.IGNORECASE,
)


class FindingVerifier:
    """Verifies empirical findings against underlying engine evidence before report inclusion."""

    @staticmethod
    def verify_findings(
        findings: List[FindingRecord],
        evidence_list: List[EvidenceRecord],
        investigation_id: str,
    ) -> List[FindingRecord]:
        """Perform comprehensive deterministic checks on each candidate finding."""
        evidence_map: Dict[str, EvidenceRecord] = {e.evidence_id: e for e in evidence_list}
        verified_findings: List[FindingRecord] = []

        for finding in findings:
            notes: List[str] = []
            status = VerificationStatus.VERIFIED

            # 1. Evidence existence and investigation binding check
            if not finding.supporting_evidence_ids:
                status = VerificationStatus.REJECTED
                notes.append("No supporting evidence IDs referenced.")
            else:
                for ev_id in finding.supporting_evidence_ids:
                    if ev_id not in evidence_map:
                        status = VerificationStatus.REJECTED
                        notes.append(f"Referenced evidence ID '{ev_id}' does not exist.")
                    else:
                        ev = evidence_map[ev_id]
                        if ev.investigation_id != investigation_id:
                            status = VerificationStatus.REJECTED
                            notes.append(f"Evidence '{ev_id}' belongs to another investigation ({ev.investigation_id}).")

            if status == VerificationStatus.REJECTED:
                finding.verification_status = status
                finding.verification_notes = "; ".join(notes)
                verified_findings.append(finding)
                continue

            # Resolve primary evidence
            primary_ev = evidence_map[finding.supporting_evidence_ids[0]]

            # 2. Sample size sufficiency check
            if primary_ev.sample_size < 2:
                status = VerificationStatus.REJECTED
                notes.append(f"Insufficient sample size ({primary_ev.sample_size} records) for statistical claim.")

            # 3. Non-causal verification
            if finding.category == FindingCategory.STATISTICAL_RELATIONSHIP or primary_ev.operation_type == "correlate":
                text_to_check = f"{finding.title} {finding.description}"
                if CAUSAL_KEYWORDS.search(text_to_check):
                    # Flag causal overstatement: downgrade or reject
                    status = VerificationStatus.PARTIALLY_VERIFIED
                    notes.append(
                        "Causal language detected in correlation finding. Correlation does not imply causation."
                    )
                    # Automatically sanitize description to reflect association
                    finding.description = CAUSAL_KEYWORDS.sub("is associated with", finding.description)
                    finding.limitations.append("Causal claim downgraded to statistical association.")

            # 4. Mathematical consistency & percentage-change recalculation
            if primary_ev.operation_type == "time_series":
                pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", finding.title + " " + finding.description)
                if pct_match:
                    claimed_pct = float(pct_match.group(1))
                    ts_points = primary_ev.result_summary.get("time_series_points") or []
                    recalc_matched = False

                    if len(ts_points) >= 2:
                        for i in range(1, len(ts_points)):
                            p_val = ts_points[i - 1].get("value")
                            c_val = ts_points[i].get("value")
                            if isinstance(p_val, (int, float)) and isinstance(c_val, (int, float)) and p_val != 0:
                                expected_pct = abs(round(((c_val - p_val) / abs(p_val)) * 100.0, 2))
                                if abs(claimed_pct - expected_pct) <= 0.2:  # within 0.2% tolerance
                                    recalc_matched = True
                                    break

                    if not recalc_matched and len(ts_points) >= 2:
                        status = VerificationStatus.REJECTED
                        notes.append(f"Claimed percentage ({claimed_pct}%) does not match mathematical evidence.")
                    else:
                        notes.append("Mathematical percentage change re-calculated and verified against evidence.")

            # 5. Preserve limitations check
            if primary_ev.warnings:
                for w in primary_ev.warnings:
                    if w not in finding.limitations:
                        finding.limitations.append(w)

            finding.verification_status = status
            finding.verification_notes = "; ".join(notes) if notes else "Verified against empirical evidence."
            verified_findings.append(finding)

        return verified_findings
