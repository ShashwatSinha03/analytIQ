"use client";

import React, { useState } from "react";
import { InvestigationReport, EvidenceRecord } from "@/types/api";
import {
  AlertTriangle,
  Info,
  ArrowLeft,
  Calendar,
  Database,
  Printer,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { InspectorDrawer } from "@/components/ui/InspectorDrawer";

interface InvestigationReportViewProps {
  report: InvestigationReport;
  onBackToTelemetry?: () => void;
}

export function InvestigationReportView({
  report,
  onBackToTelemetry,
}: InvestigationReportViewProps) {
  const [activeEvidenceFilter, setActiveEvidenceFilter] = useState<string | null>(
    null
  );
  const [expandedFindings, setExpandedFindings] = useState<
    Record<string, boolean>
  >({});
  const [drawerEvidence, setDrawerEvidence] = useState<EvidenceRecord | null>(
    null
  );

  const toggleFinding = (id: string) => {
    setExpandedFindings((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const filteredEvidence = activeEvidenceFilter
    ? report.supporting_evidence.filter(
        (e) => e.evidence_id === activeEvidenceFilter
      )
    : report.supporting_evidence;

  return (
    <div className="space-y-8 max-w-5xl mx-auto pb-12 animate-fade-up">
      {/* Header Actions */}
      <div className="flex items-center justify-between border-b border-white/[0.07] pb-4 no-print">
        {onBackToTelemetry ? (
          <button
            type="button"
            onClick={onBackToTelemetry}
            className="flex items-center gap-1.5 text-xs font-mono text-[#A1A1AA] hover:text-[#F4F4F6] transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to DAG Telemetry</span>
          </button>
        ) : (
          <div />
        )}

        <button
          type="button"
          onClick={() => window.print()}
          className="flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-medium rounded-lg cred-well hover:border-white/20 text-[#D4D4D8] hover:text-white transition-colors tactile-btn"
        >
          <Printer className="w-3.5 h-3.5" />
          <span>Export / Print Report</span>
        </button>
      </div>

      {/* Report Header Card */}
      <div className="p-6 sm:p-8 rounded-2xl cred-card print-reset space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="inline-flex items-center gap-2">
            <span className="text-[10px] font-mono uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-white/5 border border-white/10 text-[#D4D4D8]">
              Executive Investigation Brief
            </span>
            <span className="text-[11px] text-[#71717A] font-mono">
              ID: {report.report_id.slice(0, 8)}
            </span>
          </div>
          <div className="text-xs text-[#A1A1AA] flex items-center gap-1.5 font-mono">
            <Calendar className="w-3.5 h-3.5" />
            <span>
              {new Date(report.generated_at).toLocaleDateString(undefined, {
                year: "numeric",
                month: "short",
                day: "numeric",
                hour: "2-digit",
                minute: "2-digit",
              })}
            </span>
          </div>
        </div>

        <div>
          <h1 className="font-display text-xl sm:text-2xl font-extrabold tracking-tight text-[#F4F4F6] leading-snug">
            {report.original_question}
          </h1>
          <div className="text-xs text-[#A1A1AA] mt-2 font-mono flex flex-wrap items-center gap-2">
            <Database className="w-3.5 h-3.5 text-sky-400" />
            <span>Dataset: {report.dataset_filename}</span>
            <span>·</span>
            <span>Investigation: {report.investigation_id.slice(0, 8)}</span>
          </div>
        </div>
      </div>

      {/* Executive Summary */}
      <section className="space-y-3">
        <h2 className="text-[10px] font-mono font-semibold uppercase tracking-[0.08em] text-[#71717A]">
          Executive Summary
        </h2>
        <div className="p-6 rounded-xl cred-surface print-reset text-sm text-[#D4D4D8] leading-relaxed font-sans whitespace-pre-line">
          {report.executive_summary}
        </div>
      </section>

      {/* Verified Findings */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-[10px] font-mono font-semibold uppercase tracking-[0.08em] text-[#71717A]">
            Verified Findings ({report.key_findings.length})
          </h2>
          <span className="text-[11px] font-mono text-[#71717A]">
            Bound to deterministic statistical computations
          </span>
        </div>

        <div className="space-y-3">
          {report.key_findings.map((finding) => {
            const isExpanded = expandedFindings[finding.finding_id] ?? false;
            return (
              <div
                key={finding.finding_id}
                className="rounded-xl cred-surface print-reset overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => toggleFinding(finding.finding_id)}
                  className="w-full text-left p-4 sm:p-5 hover:bg-white/[0.03] flex items-start justify-between gap-3 transition-colors"
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-display text-sm font-bold text-[#F4F4F6]">
                        {finding.title}
                      </span>
                      <span
                        className={`text-[10px] font-mono uppercase px-2 py-0.5 rounded border ${
                          finding.verification_status === "verified"
                            ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                            : finding.verification_status === "partially_verified"
                            ? "bg-amber-500/10 border-amber-500/30 text-amber-300"
                            : "cred-well text-[#A1A1AA]"
                        }`}
                      >
                        {finding.verification_status}
                      </span>
                      {typeof finding.confidence_score === "number" && (
                        <span className="text-[10px] font-mono text-[#A1A1AA] tabular-nums">
                          Conf: {(finding.confidence_score * 100).toFixed(0)}%
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[#D4D4D8] leading-relaxed">
                      {finding.description}
                    </p>
                  </div>

                  <div className="text-[#A1A1AA] shrink-0 mt-1">
                    {isExpanded ? (
                      <ChevronUp className="w-4 h-4" />
                    ) : (
                      <ChevronDown className="w-4 h-4" />
                    )}
                  </div>
                </button>

                {isExpanded && (
                  <div className="p-4 sm:p-5 border-t border-white/[0.06] bg-[#0C0C0F] print-reset space-y-3 text-xs">
                    {finding.verification_notes && (
                      <div>
                        <span className="text-[10px] font-mono uppercase text-[#71717A]">
                          Verification Audit Notes
                        </span>
                        <p className="text-[#D4D4D8] text-[11px] mt-1">
                          {finding.verification_notes}
                        </p>
                      </div>
                    )}

                    {finding.supporting_evidence_ids.length > 0 && (
                      <div>
                        <span className="text-[10px] font-mono uppercase text-[#71717A]">
                          Supporting Evidence Traceability
                        </span>
                        <div className="flex flex-wrap gap-1.5 mt-1.5">
                          {finding.supporting_evidence_ids.map((eid) => (
                            <button
                              key={eid}
                              type="button"
                              onClick={() => {
                                setActiveEvidenceFilter(eid);
                                const ev = report.supporting_evidence.find(
                                  (e) => e.evidence_id === eid
                                );
                                if (ev) setDrawerEvidence(ev);
                              }}
                              className="font-mono text-[11px] px-2.5 py-0.5 rounded-md cred-well hover:border-white/20 text-sky-300 transition-colors"
                            >
                              {eid}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {finding.limitations && finding.limitations.length > 0 && (
                      <div>
                        <span className="text-[10px] font-mono uppercase text-[#71717A]">
                          Finding Limitations
                        </span>
                        <ul className="list-disc list-inside text-[11px] text-[#A1A1AA] mt-1 space-y-0.5">
                          {finding.limitations.map((lim, idx) => (
                            <li key={idx}>{lim}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Supporting Evidence Table */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[10px] font-mono font-semibold uppercase tracking-[0.08em] text-[#71717A]">
            Supporting Evidence Provenance ({report.supporting_evidence.length})
          </h2>
          {activeEvidenceFilter && (
            <button
              type="button"
              onClick={() => setActiveEvidenceFilter(null)}
              className="text-xs text-sky-400 hover:underline font-mono"
            >
              Show all evidence ({report.supporting_evidence.length})
            </button>
          )}
        </div>

        <div className="rounded-xl cred-surface print-reset overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono border-collapse">
              <thead>
                <tr className="border-b border-white/[0.07] bg-[#0C0C0F] text-[#71717A] text-[10px] uppercase">
                  <th className="py-2.5 px-3.5">Evidence ID</th>
                  <th className="py-2.5 px-3.5">Operation</th>
                  <th className="py-2.5 px-3.5">Provenance</th>
                  <th className="py-2.5 px-3.5">Sample Size</th>
                  <th className="py-2.5 px-3.5">Columns</th>
                  <th className="py-2.5 px-3.5">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05] text-[#D4D4D8] text-[11px]">
                {filteredEvidence.map((ev) => (
                  <tr
                    key={ev.evidence_id}
                    onClick={() => setDrawerEvidence(ev)}
                    className="hover:bg-white/[0.04] cursor-pointer transition-colors"
                  >
                    <td className="py-2.5 px-3.5 font-semibold text-sky-300">
                      {ev.evidence_id}
                    </td>
                    <td className="py-2.5 px-3.5 uppercase text-[10px] text-[#A1A1AA]">
                      {ev.operation_type}
                    </td>
                    <td className="py-2.5 px-3.5 text-[#A1A1AA]">
                      {ev.result_provenance || "deterministic_engine"}
                    </td>
                    <td className="py-2.5 px-3.5 tabular-nums">
                      {(ev.sample_size ?? 0).toLocaleString()}
                    </td>
                    <td className="py-2.5 px-3.5 text-[#A1A1AA] max-w-xs truncate">
                      {(ev.referenced_columns ?? []).join(", ")}
                    </td>
                    <td className="py-2.5 px-3.5 text-[#A1A1AA] tabular-nums">
                      {typeof ev.execution_duration_ms === "number"
                        ? `${ev.execution_duration_ms.toFixed(1)} ms`
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Limitations & Unanswered Questions */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {report.limitations_and_assumptions &&
          report.limitations_and_assumptions.length > 0 && (
            <div className="p-4 rounded-xl cred-surface print-reset space-y-2">
              <h3 className="font-display text-xs font-bold text-[#F4F4F6] flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-amber-400" />
                <span>Limitations &amp; Analytical Assumptions</span>
              </h3>
              <ul className="list-disc list-inside text-xs text-[#A1A1AA] space-y-1">
                {report.limitations_and_assumptions.map((item, idx) => (
                  <li key={idx} className="leading-relaxed">
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          )}

        {report.unanswered_questions &&
          report.unanswered_questions.length > 0 && (
            <div className="p-4 rounded-xl cred-surface print-reset space-y-2">
              <h3 className="font-display text-xs font-bold text-[#F4F4F6] flex items-center gap-1.5">
                <Info className="w-4 h-4 text-sky-400" />
                <span>Open &amp; Unanswered Questions</span>
              </h3>
              <ul className="list-disc list-inside text-xs text-[#A1A1AA] space-y-1">
                {report.unanswered_questions.map((item, idx) => (
                  <li key={idx} className="leading-relaxed">
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          )}
      </div>

      {/* Methodology */}
      {report.methodology && report.methodology.length > 0 && (
        <section className="p-4 rounded-xl cred-surface print-reset space-y-2">
          <h3 className="text-[10px] font-mono font-semibold uppercase tracking-[0.08em] text-[#71717A]">
            Investigation Methodology
          </h3>
          <div className="space-y-1 text-xs text-[#D4D4D8] font-mono">
            {report.methodology.map((m, idx) => (
              <div key={idx} className="flex items-start gap-2">
                <span className="text-[#71717A]">{idx + 1}.</span>
                <span>{m}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Evidence Detail Drawer */}
      <InspectorDrawer
        isOpen={Boolean(drawerEvidence)}
        onClose={() => setDrawerEvidence(null)}
        title={`Evidence ${drawerEvidence?.evidence_id ?? ""}`}
        subtitle={
          drawerEvidence
            ? `${drawerEvidence.result_provenance || "deterministic_engine"} · N = ${(drawerEvidence.sample_size ?? 0).toLocaleString()}`
            : undefined
        }
      >
        {drawerEvidence && (
          <div className="space-y-4 text-xs font-mono">
            <div className="p-3.5 rounded-xl cred-well space-y-1">
              <div className="text-[10px] uppercase text-[#71717A]">
                Provenance &amp; Duration
              </div>
              <div className="text-[#F4F4F6]">
                {drawerEvidence.result_provenance || "deterministic_engine"} ·{" "}
                {typeof drawerEvidence.execution_duration_ms === "number"
                  ? `${drawerEvidence.execution_duration_ms.toFixed(1)} ms`
                  : "—"}
              </div>
            </div>
            <div className="p-3.5 rounded-xl cred-well space-y-2">
              <div className="text-[10px] uppercase text-[#71717A]">
                Result Summary
              </div>
              <pre className="text-[11px] text-[#D4D4D8] overflow-x-auto whitespace-pre-wrap break-words">
                {JSON.stringify(drawerEvidence.result_summary, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </InspectorDrawer>
    </div>
  );
}
