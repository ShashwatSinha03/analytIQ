"use client";

import React, { useState } from "react";
import { InvestigationReport, FindingRecord, EvidenceRecord } from "@/types/api";
import {
  FileText,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Info,
  ArrowLeft,
  Calendar,
  Layers,
  Database,
  Printer,
  ChevronDown,
  ChevronUp,
} from "lucide-react";

interface InvestigationReportViewProps {
  report: InvestigationReport;
  onBackToTelemetry?: () => void;
}

export function InvestigationReportView({
  report,
  onBackToTelemetry,
}: InvestigationReportViewProps) {
  const [activeEvidenceFilter, setActiveEvidenceFilter] = useState<string | null>(null);
  const [expandedFindings, setExpandedFindings] = useState<Record<string, boolean>>({});

  const toggleFinding = (id: string) => {
    setExpandedFindings((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const filteredEvidence = activeEvidenceFilter
    ? report.supporting_evidence.filter((e) => e.evidence_id === activeEvidenceFilter)
    : report.supporting_evidence;

  return (
    <div className="space-y-8 max-w-5xl mx-auto pb-12">
      {/* Header Actions */}
      <div className="flex items-center justify-between border-b border-neutral-800 pb-4">
        {onBackToTelemetry ? (
          <button
            onClick={onBackToTelemetry}
            className="flex items-center gap-1.5 text-xs text-neutral-400 hover:text-neutral-200 transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to Telemetry</span>
          </button>
        ) : (
          <div />
        )}

        <button
          onClick={() => window.print()}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded bg-[#19191b] hover:bg-neutral-800 border border-neutral-700/80 text-neutral-300 transition-colors"
        >
          <Printer className="w-3.5 h-3.5" />
          <span>Export / Print</span>
        </button>
      </div>

      {/* Report Header Card */}
      <div className="p-6 rounded-xl border border-neutral-800 bg-[#141415] space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="inline-flex items-center gap-2">
            <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded bg-neutral-800 text-neutral-300">
              Executive Investigation Report
            </span>
            <span className="text-xs text-neutral-400 font-mono">
              ID: {report.report_id.slice(0, 8)}
            </span>
          </div>
          <div className="text-xs text-neutral-400 flex items-center gap-1.5 font-mono">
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
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-neutral-100">
            {report.original_question}
          </h1>
          <div className="text-xs text-neutral-400 mt-1 font-mono flex items-center gap-2">
            <Database className="w-3.5 h-3.5 text-neutral-500" />
            <span>Dataset: {report.dataset_filename}</span>
            <span>·</span>
            <span>Investigation ID: {report.investigation_id.slice(0, 8)}</span>
          </div>
        </div>
      </div>

      {/* Executive Summary Narrative */}
      <section className="space-y-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
          Executive Summary
        </h2>
        <div className="p-5 rounded-lg border border-neutral-800 bg-[#19191b] text-sm text-neutral-200 leading-relaxed font-sans whitespace-pre-line">
          {report.executive_summary}
        </div>
      </section>

      {/* Key Verified Findings */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
            Verified Findings ({report.key_findings.length})
          </h2>
          <span className="text-[11px] text-neutral-400">
            Each finding is verified against deterministic computation.
          </span>
        </div>

        <div className="space-y-3">
          {report.key_findings.map((finding) => {
            const isExpanded = expandedFindings[finding.finding_id] ?? false;
            return (
              <div
                key={finding.finding_id}
                className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden transition-colors"
              >
                <div
                  onClick={() => toggleFinding(finding.finding_id)}
                  className="p-4 cursor-pointer hover:bg-[#202023] flex items-start justify-between gap-3"
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-sm font-semibold text-neutral-100">
                        {finding.title}
                      </span>
                      <span
                        className={`text-[10px] font-mono uppercase px-2 py-0.5 rounded border ${
                          finding.verification_status === "verified"
                            ? "bg-emerald-950/60 border-emerald-800 text-emerald-300"
                            : finding.verification_status === "partially_verified"
                            ? "bg-amber-950/60 border-amber-800 text-amber-300"
                            : "bg-neutral-800 border-neutral-700 text-neutral-400"
                        }`}
                      >
                        {finding.verification_status}
                      </span>
                      <span className="text-[10px] font-mono text-neutral-400">
                        Conf: {(finding.confidence_score * 100).toFixed(0)}%
                      </span>
                    </div>
                    <p className="text-xs text-neutral-300 leading-relaxed">
                      {finding.description}
                    </p>
                  </div>

                  <div className="text-neutral-400 shrink-0 mt-1">
                    {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                  </div>
                </div>

                {/* Collapsible Details */}
                {isExpanded && (
                  <div className="p-4 border-t border-neutral-800 bg-[#141415] space-y-3 text-xs">
                    {finding.verification_notes && (
                      <div>
                        <span className="text-[11px] font-mono text-neutral-400">
                          Verification Audit Notes:
                        </span>
                        <p className="text-neutral-300 text-[11px] mt-0.5">
                          {finding.verification_notes}
                        </p>
                      </div>
                    )}

                    {finding.supporting_evidence_ids.length > 0 && (
                      <div>
                        <span className="text-[11px] font-mono text-neutral-400">
                          Supporting Evidence Traceability:
                        </span>
                        <div className="flex flex-wrap gap-1.5 mt-1">
                          {finding.supporting_evidence_ids.map((eid) => (
                            <button
                              key={eid}
                              onClick={() => setActiveEvidenceFilter(eid)}
                              className="font-mono text-[11px] px-2 py-0.5 rounded bg-neutral-800 hover:bg-neutral-700 text-neutral-300 border border-neutral-700/80"
                            >
                              {eid}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {finding.limitations && finding.limitations.length > 0 && (
                      <div>
                        <span className="text-[11px] font-mono text-neutral-400">
                          Finding Limitations:
                        </span>
                        <ul className="list-disc list-inside text-[11px] text-neutral-400 mt-0.5 space-y-0.5">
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

      {/* Supporting Evidence Provenance Table */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
            Supporting Evidence Provenance ({report.supporting_evidence.length})
          </h2>
          {activeEvidenceFilter && (
            <button
              onClick={() => setActiveEvidenceFilter(null)}
              className="text-xs text-neutral-400 hover:text-neutral-200 underline font-mono"
            >
              Show all evidence ({report.supporting_evidence.length})
            </button>
          )}
        </div>

        <div className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono border-collapse">
              <thead>
                <tr className="border-b border-neutral-800 bg-[#141415] text-neutral-400 text-[11px]">
                  <th className="py-2.5 px-3">Evidence ID</th>
                  <th className="py-2.5 px-3">Operation</th>
                  <th className="py-2.5 px-3">Engine</th>
                  <th className="py-2.5 px-3">Sample Size</th>
                  <th className="py-2.5 px-3">Referenced Columns</th>
                  <th className="py-2.5 px-3">Formula / Method</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-800/60 text-neutral-300 text-[11px]">
                {filteredEvidence.map((ev) => (
                  <tr key={ev.evidence_id} className="hover:bg-[#202023] transition-colors">
                    <td className="py-2.5 px-3 font-semibold text-neutral-200">
                      {ev.evidence_id}
                    </td>
                    <td className="py-2.5 px-3 uppercase text-[10px] text-neutral-400">
                      {ev.operation_type}
                    </td>
                    <td className="py-2.5 px-3 text-neutral-400">{ev.execution_engine}</td>
                    <td className="py-2.5 px-3">{ev.sample_size.toLocaleString()}</td>
                    <td className="py-2.5 px-3 text-neutral-400 max-w-xs truncate">
                      {ev.referenced_columns.join(", ")}
                    </td>
                    <td className="py-2.5 px-3 text-neutral-400 max-w-sm truncate">
                      {ev.calculation_formula || "Direct calculation"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Limitations, Assumptions & Unanswered Questions */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Limitations & Assumptions */}
        {report.limitations_and_assumptions && report.limitations_and_assumptions.length > 0 && (
          <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-2">
            <h3 className="text-xs font-semibold text-neutral-300 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              <span>Limitations &amp; Analytical Assumptions</span>
            </h3>
            <ul className="list-disc list-inside text-xs text-neutral-400 space-y-1">
              {report.limitations_and_assumptions.map((item, idx) => (
                <li key={idx} className="leading-relaxed">
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Unanswered Questions */}
        {report.unanswered_questions && report.unanswered_questions.length > 0 && (
          <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-2">
            <h3 className="text-xs font-semibold text-neutral-300 flex items-center gap-1.5">
              <Info className="w-4 h-4 text-blue-400" />
              <span>Open &amp; Unanswered Questions</span>
            </h3>
            <ul className="list-disc list-inside text-xs text-neutral-400 space-y-1">
              {report.unanswered_questions.map((item, idx) => (
                <li key={idx} className="leading-relaxed">
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Investigation Methodology Steps */}
      {report.methodology && report.methodology.length > 0 && (
        <section className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
            Investigation Methodology
          </h3>
          <div className="space-y-1 text-xs text-neutral-300 font-mono">
            {report.methodology.map((m, idx) => (
              <div key={idx} className="flex items-start gap-2">
                <span className="text-neutral-500">{idx + 1}.</span>
                <span>{m}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
