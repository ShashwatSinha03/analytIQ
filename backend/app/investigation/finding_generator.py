"""Deterministic generation of candidate empirical findings from collected evidence."""

import uuid
from typing import Any, Dict, List, Optional
from app.schemas.investigation import EvidenceRecord, FindingCategory, FindingRecord, VerificationStatus


class FindingGenerator:
    """Generates candidate empirical findings deterministically from actual evidence outputs."""

    @staticmethod
    def generate_findings(evidence_list: List[EvidenceRecord]) -> List[FindingRecord]:
        """Examine collected evidence records and generate candidate findings."""
        findings: List[FindingRecord] = []

        for ev in evidence_list:
            op = ev.operation_type
            summary = ev.result_summary

            # 1. Time-Series Analysis Findings
            if op == "time_series":
                ts_points = summary.get("time_series_points") or []
                if len(ts_points) >= 2:
                    # Compare adjacent points
                    for i in range(1, len(ts_points)):
                        prev_p = ts_points[i - 1]
                        curr_p = ts_points[i]
                        p_val = prev_p.get("value")
                        c_val = curr_p.get("value")

                        if isinstance(p_val, (int, float)) and isinstance(c_val, (int, float)) and p_val != 0:
                            pct_change = ((c_val - p_val) / abs(p_val)) * 100.0
                            direction = "decreased" if pct_change < 0 else "increased"
                            abs_pct = abs(round(pct_change, 2))

                            title = f"Metric {direction} by {abs_pct}% in {curr_p.get('period')}"
                            desc = (
                                f"Observed value {direction} from {round(p_val, 2)} ({prev_p.get('period')}) "
                                f"to {round(c_val, 2)} ({curr_p.get('period')}), representing a {abs_pct}% change."
                            )

                            findings.append(
                                FindingRecord(
                                    finding_id=uuid.uuid4().hex,
                                    title=title,
                                    description=desc,
                                    category=FindingCategory.DIRECT_OBSERVATION,
                                    supporting_evidence_ids=[ev.evidence_id],
                                    relevant_metrics=ev.referenced_columns,
                                    confidence_score=1.0,
                                    limitations=["Direct descriptive observation from empirical aggregate values."],
                                    verification_status=VerificationStatus.VERIFIED,
                                    requires_further_investigation=False,
                                )
                            )

            # 2. Comparison Findings
            elif op == "compare":
                stats = summary.get("statistics") or {}
                rows = summary.get("rows") or []
                if rows and len(rows) >= 2:
                    # Sort by mean or count
                    first_col = ev.referenced_columns[0] if ev.referenced_columns else "metric"
                    group_col = ev.referenced_columns[1] if len(ev.referenced_columns) > 1 else "group"

                    # Find highest and lowest group values
                    valid_group_rows = [r for r in rows if "mean" in r and r.get("mean") is not None]
                    if valid_group_rows:
                        sorted_groups = sorted(valid_group_rows, key=lambda x: x.get("mean", 0), reverse=True)
                        top_g = sorted_groups[0]
                        low_g = sorted_groups[-1]
                        g_key = [k for k in top_g.keys() if k not in ("count", "mean", "median", "std", "variance", "min", "max")]
                        g_name_key = g_key[0] if g_key else "group_value"

                        title = f"Significant variance across cohorts for {first_col}"
                        desc = (
                            f"Cohort '{top_g.get(g_name_key)}' recorded highest average of {round(top_g.get('mean'), 2)}, "
                            f"while '{low_g.get(g_name_key)}' recorded lowest average of {round(low_g.get('mean'), 2)}."
                        )

                        findings.append(
                            FindingRecord(
                                finding_id=uuid.uuid4().hex,
                                title=title,
                                description=desc,
                                category=FindingCategory.COMPARISON,
                                supporting_evidence_ids=[ev.evidence_id],
                                relevant_metrics=[first_col],
                                confidence_score=0.95,
                                limitations=["Differences in averages do not control for confounding variables."],
                                verification_status=VerificationStatus.VERIFIED,
                                requires_further_investigation=False,
                            )
                        )

            # 3. Correlation Findings
            elif op == "correlate":
                stats = summary.get("statistics") or {}
                coeff = stats.get("coefficient")
                p_val = stats.get("p_value")
                method = stats.get("method", "pearson")

                if coeff is not None:
                    abs_c = abs(coeff)
                    strength = "strong" if abs_c >= 0.7 else "moderate" if abs_c >= 0.4 else "weak"
                    sign = "positive" if coeff > 0 else "negative"

                    cols_str = " and ".join(ev.referenced_columns)
                    title = f"{strength.capitalize()} {sign} correlation between {cols_str}"
                    desc = (
                        f"Computed {method} correlation coefficient r = {round(coeff, 3)} "
                        f"(p-value = {round(p_val, 4) if p_val is not None else 'N/A'}, sample size = {ev.sample_size})."
                    )

                    conf = round(1.0 - p_val, 3) if p_val is not None and 0.0 <= p_val <= 1.0 else 0.8

                    findings.append(
                        FindingRecord(
                            finding_id=uuid.uuid4().hex,
                            title=title,
                            description=desc,
                            category=FindingCategory.STATISTICAL_RELATIONSHIP,
                            supporting_evidence_ids=[ev.evidence_id],
                            relevant_metrics=ev.referenced_columns,
                            confidence_score=conf,
                            limitations=[
                                "Non-causal statistical correlation.",
                                "Correlation alone does not imply causation or direct mechanistic link.",
                            ],
                            verification_status=VerificationStatus.VERIFIED,
                            requires_further_investigation=True,
                        )
                    )

            # 4. Anomaly Detection Findings
            elif op == "detect_anomalies":
                anomaly_count = summary.get("anomaly_count", 0)
                eval_rows = summary.get("evaluated_rows", ev.sample_size)
                contamination = summary.get("contamination_rate", 0.0)

                title = f"Identified {anomaly_count} anomalous records ({round(contamination * 100, 1)}% of total)"
                desc = (
                    f"Outlier detection using {summary.get('algorithm', 'model')} flagged {anomaly_count} "
                    f"atypical observations out of {eval_rows} evaluated records."
                )

                findings.append(
                    FindingRecord(
                        finding_id=uuid.uuid4().hex,
                        title=title,
                        description=desc,
                        category=FindingCategory.ANOMALY,
                        supporting_evidence_ids=[ev.evidence_id],
                        relevant_metrics=ev.referenced_columns,
                        confidence_score=0.9,
                        limitations=[
                            "Statistical outliers reflect unusual empirical distributions, not necessarily errors or fraud.",
                        ],
                        verification_status=VerificationStatus.VERIFIED,
                        requires_further_investigation=anomaly_count > 0,
                    )
                )

            # 5. Clustering Findings
            elif op == "cluster":
                n_clusters = summary.get("n_clusters", 0)
                noise_points = summary.get("noise_points", 0)
                eval_metrics = summary.get("evaluation") or {}
                sil_score = eval_metrics.get("silhouette_score")

                sil_text = f" (silhouette score: {round(sil_score, 3)})" if sil_score is not None else ""
                title = f"Discovered {n_clusters} natural behavioral clusters{sil_text}"
                desc = (
                    f"Clustering partitioned {ev.sample_size} records into {n_clusters} distinct groups."
                    + (f" Isolated {noise_points} noise points." if noise_points else "")
                )

                findings.append(
                    FindingRecord(
                        finding_id=uuid.uuid4().hex,
                        title=title,
                        description=desc,
                        category=FindingCategory.CLUSTER_PROFILE,
                        supporting_evidence_ids=[ev.evidence_id],
                        relevant_metrics=ev.referenced_columns,
                        confidence_score=round(sil_score, 2) if sil_score is not None and 0.0 <= sil_score <= 1.0 else 0.85,
                        limitations=[
                            "Unsupervised groupings reflect relative feature proximity, not ground truth segments.",
                        ],
                        verification_status=VerificationStatus.VERIFIED,
                        requires_further_investigation=False,
                    )
                )

            # 6. Aggregation / Ranking Findings
            elif op in ("aggregate", "rank"):
                rows = summary.get("rows") or []
                if rows:
                    cols = summary.get("columns") or []
                    title = f"Summary calculation over {len(rows)} groups for {', '.join(ev.referenced_columns)}"
                    desc = f"Aggregated {summary.get('total_rows', len(rows))} records across {', '.join(ev.referenced_columns)}."

                    findings.append(
                        FindingRecord(
                            finding_id=uuid.uuid4().hex,
                            title=title,
                            description=desc,
                            category=FindingCategory.DIRECT_OBSERVATION,
                            supporting_evidence_ids=[ev.evidence_id],
                            relevant_metrics=ev.referenced_columns,
                            confidence_score=1.0,
                            limitations=["Direct aggregate calculation."],
                            verification_status=VerificationStatus.VERIFIED,
                            requires_further_investigation=False,
                        )
                    )

        return findings
