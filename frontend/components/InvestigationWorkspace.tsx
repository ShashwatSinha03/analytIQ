"use client";

import React, { useState, useEffect } from "react";
import {
  generateInvestigationPlan,
  createInvestigation,
  getInvestigation,
  listDatasetInvestigations,
} from "@/lib/api";
import {
  DatasetDetailResponse,
  InvestigationPlan,
  InvestigationRecord,
  InvestigationSummaryResponse,
  StepExecutionRecord,
  EvidenceRecord,
  FindingRecord,
} from "@/types/api";
import {
  BrainCircuit,
  Play,
  CheckCircle2,
  AlertTriangle,
  Clock,
  FileText,
  ChevronRight,
  Database,
  ArrowRight,
  ShieldCheck,
  Search,
  Sparkles,
} from "lucide-react";
import { InvestigationReportView } from "./InvestigationReportView";

interface InvestigationWorkspaceProps {
  dataset: DatasetDetailResponse;
  initialInvestigationId?: string | null;
}

export function InvestigationWorkspace({
  dataset,
  initialInvestigationId,
}: InvestigationWorkspaceProps) {
  const { metadata } = dataset;

  // Input & Planning State
  const [question, setQuestion] = useState("");
  const [planningLoading, setPlanningLoading] = useState(false);
  const [planningError, setPlanningError] = useState<string | null>(null);
  const [plan, setPlan] = useState<InvestigationPlan | null>(null);

  // Execution State
  const [executing, setExecuting] = useState(false);
  const [executionError, setExecutionError] = useState<string | null>(null);
  const [investigation, setInvestigation] = useState<InvestigationRecord | null>(null);

  // History State
  const [history, setHistory] = useState<InvestigationSummaryResponse[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  // Active sub-view: "setup" | "execution" | "report"
  const [viewMode, setViewMode] = useState<"setup" | "execution" | "report">("setup");
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceRecord | null>(null);

  // Load history on mount
  useEffect(() => {
    loadHistory();
  }, [metadata.dataset_id]);

  // Load initial investigation if specified
  useEffect(() => {
    if (initialInvestigationId) {
      loadInvestigationDetails(initialInvestigationId);
    }
  }, [initialInvestigationId]);

  const loadHistory = async () => {
    setHistoryLoading(true);
    try {
      const res = await listDatasetInvestigations(metadata.dataset_id);
      setHistory(res);
    } catch {
      // Non-fatal if history cannot be loaded
    } finally {
      setHistoryLoading(false);
    }
  };

  const loadInvestigationDetails = async (id: string) => {
    try {
      const res = await getInvestigation(id);
      setInvestigation(res.investigation);
      if (res.investigation.report) {
        setViewMode("report");
      } else {
        setViewMode("execution");
      }
    } catch (err: unknown) {
      setExecutionError(err instanceof Error ? err.message : "Failed to load investigation.");
    }
  };

  const handleCompilePlan = async () => {
    if (!question.trim()) return;
    setPlanningLoading(true);
    setPlanningError(null);
    setPlan(null);
    setInvestigation(null);
    setViewMode("setup");

    try {
      const res = await generateInvestigationPlan(metadata.dataset_id, question.trim());
      setPlan(res.plan);
    } catch (err: unknown) {
      setPlanningError(err instanceof Error ? err.message : "Failed to compile investigation plan.");
    } finally {
      setPlanningLoading(false);
    }
  };

  const handleExecuteInvestigation = async () => {
    if (!question.trim()) return;
    setExecuting(true);
    setExecutionError(null);

    try {
      const res = await createInvestigation(
        metadata.dataset_id,
        question.trim(),
        plan || undefined
      );
      setInvestigation(res.investigation);
      setViewMode("execution");
      loadHistory();
    } catch (err: unknown) {
      setExecutionError(err instanceof Error ? err.message : "Failed to execute investigation.");
    } finally {
      setExecuting(false);
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "completed":
        return (
          <span className="px-2 py-0.5 rounded bg-emerald-950/60 border border-emerald-800 text-emerald-300 font-mono text-[11px]">
            Completed
          </span>
        );
      case "partially_completed":
        return (
          <span className="px-2 py-0.5 rounded bg-amber-950/60 border border-amber-800 text-amber-300 font-mono text-[11px]">
            Partially Completed
          </span>
        );
      case "failed":
        return (
          <span className="px-2 py-0.5 rounded bg-rose-950/60 border border-rose-800 text-rose-300 font-mono text-[11px]">
            Failed
          </span>
        );
      case "running":
        return (
          <span className="px-2 py-0.5 rounded bg-blue-950/60 border border-blue-800 text-blue-300 font-mono text-[11px] animate-pulse">
            Executing...
          </span>
        );
      default:
        return (
          <span className="px-2 py-0.5 rounded bg-neutral-800 text-neutral-400 font-mono text-[11px]">
            {status}
          </span>
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Navigation & Sub-views */}
      <div className="flex items-center justify-between border-b border-neutral-800 pb-3">
        <div className="flex items-center gap-2">
          <BrainCircuit className="w-5 h-5 text-neutral-300" />
          <h2 className="text-sm font-semibold text-neutral-100">AI Investigation Workspace</h2>
        </div>

        {investigation && (
          <div className="flex items-center gap-2 text-xs">
            <button
              onClick={() => setViewMode("setup")}
              className={`px-2.5 py-1 rounded transition-colors ${
                viewMode === "setup"
                  ? "bg-neutral-800 text-neutral-100 font-medium"
                  : "text-neutral-400 hover:text-neutral-200"
              }`}
            >
              Question &amp; Plan
            </button>
            <button
              onClick={() => setViewMode("execution")}
              className={`px-2.5 py-1 rounded transition-colors ${
                viewMode === "execution"
                  ? "bg-neutral-800 text-neutral-100 font-medium"
                  : "text-neutral-400 hover:text-neutral-200"
              }`}
            >
              Execution Telemetry
            </button>
            {investigation.report && (
              <button
                onClick={() => setViewMode("report")}
                className={`px-2.5 py-1 rounded transition-colors flex items-center gap-1.5 ${
                  viewMode === "report"
                    ? "bg-neutral-100 text-neutral-900 font-semibold"
                    : "bg-[#232325] text-neutral-200 hover:bg-neutral-700"
                }`}
              >
                <FileText className="w-3.5 h-3.5" />
                <span>Executive Report</span>
              </button>
            )}
          </div>
        )}
      </div>

      {/* VIEW: EXECUTIVE REPORT */}
      {viewMode === "report" && investigation?.report && (
        <InvestigationReportView
          report={investigation.report}
          onBackToTelemetry={() => setViewMode("execution")}
        />
      )}

      {/* VIEW: SETUP & PLANNING */}
      {(viewMode === "setup" || (!investigation && viewMode === "execution")) && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Question & Plan Builder (2 cols) */}
          <div className="lg:col-span-2 space-y-4">
            {/* Question Input Card */}
            <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-3">
              <label className="block text-xs font-semibold text-neutral-200">
                Analytical Investigation Question
              </label>
              <textarea
                rows={3}
                placeholder="e.g. Which customer segments exhibit unusually high attrition and what factors correlate with churn?"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                className="w-full text-xs p-3 rounded bg-[#141415] border border-neutral-700/80 text-neutral-100 placeholder-neutral-500 focus:outline-none focus:border-neutral-500 leading-relaxed font-sans"
              />

              <div className="flex items-center justify-between pt-1">
                <span className="text-[11px] text-neutral-400">
                  Formulates deterministic multi-step plans verified by evidence.
                </span>
                <div className="flex items-center gap-2">
                  <button
                    onClick={handleCompilePlan}
                    disabled={planningLoading || executing || !question.trim()}
                    className="px-3 py-1.5 text-xs font-medium rounded bg-[#232325] hover:bg-neutral-700 text-neutral-200 transition-colors disabled:opacity-50"
                  >
                    {planningLoading ? "Compiling Plan..." : "Compile Plan"}
                  </button>
                  <button
                    onClick={handleExecuteInvestigation}
                    disabled={executing || !question.trim()}
                    className="flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors disabled:opacity-50"
                  >
                    <Play className="w-3 h-3 fill-current" />
                    <span>{executing ? "Investigating..." : "Run Investigation"}</span>
                  </button>
                </div>
              </div>
            </div>

            {/* Planning Error */}
            {planningError && (
              <div className="p-3 rounded-lg border border-rose-900/50 bg-rose-950/20 text-rose-300 text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{planningError}</span>
              </div>
            )}

            {/* Execution Error */}
            {executionError && (
              <div className="p-3 rounded-lg border border-rose-900/50 bg-rose-950/20 text-rose-300 text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{executionError}</span>
              </div>
            )}

            {/* Compiled Plan Preview */}
            {plan && (
              <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-4">
                <div className="flex items-center justify-between border-b border-neutral-800 pb-3">
                  <div>
                    <h3 className="text-xs font-semibold text-neutral-200">
                      Compiled Investigation Plan
                    </h3>
                    <div className="text-[11px] text-neutral-400 mt-0.5 font-mono">
                      Intent: <span className="text-neutral-200 capitalize">{plan.intent}</span> ·
                      Confidence: {(plan.confidence * 100).toFixed(0)}%
                    </div>
                  </div>
                  <button
                    onClick={handleExecuteInvestigation}
                    disabled={executing}
                    className="px-3 py-1.5 text-xs font-semibold rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors"
                  >
                    Execute This Plan
                  </button>
                </div>

                {/* Clarification Alert if required */}
                {plan.requires_clarification && plan.clarification && (
                  <div className="p-3 rounded border border-amber-900/50 bg-amber-950/20 text-xs text-amber-300 space-y-1">
                    <div className="font-semibold flex items-center gap-1.5">
                      <AlertTriangle className="w-4 h-4" />
                      <span>Clarification Recommended:</span>
                    </div>
                    <p className="text-[11px]">{plan.clarification.question}</p>
                    {plan.clarification.candidates.length > 0 && (
                      <div className="flex flex-wrap gap-1 mt-1">
                        {plan.clarification.candidates.map((cand, idx) => (
                          <span
                            key={idx}
                            className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-neutral-800 text-neutral-300"
                          >
                            {cand}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* Column Mappings Traceability */}
                {((plan.mapped_metrics && plan.mapped_metrics.length > 0) ||
                  (plan.mapped_dimensions && plan.mapped_dimensions.length > 0)) && (
                  <div className="space-y-1.5 text-xs">
                    <span className="text-[11px] font-mono text-neutral-400">
                      Semantic Column Mappings:
                    </span>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {plan.mapped_metrics?.map((m, idx) => (
                        <div
                          key={`metric-${idx}`}
                          className="p-2 rounded bg-[#141415] border border-neutral-800 flex items-center justify-between text-[11px] font-mono"
                        >
                          <span className="text-neutral-400 truncate">&ldquo;{m.user_term}&rdquo;</span>
                          <ArrowRight className="w-3 h-3 text-neutral-400 shrink-0 mx-1" />
                          <span className="text-neutral-200 font-semibold truncate">
                            {m.mapped_column || "unmapped"}
                          </span>
                        </div>
                      ))}
                      {plan.mapped_dimensions?.map((d, idx) => (
                        <div
                          key={`dim-${idx}`}
                          className="p-2 rounded bg-[#141415] border border-neutral-800 flex items-center justify-between text-[11px] font-mono"
                        >
                          <span className="text-neutral-400 truncate">&ldquo;{d.user_term}&rdquo;</span>
                          <ArrowRight className="w-3 h-3 text-neutral-400 shrink-0 mx-1" />
                          <span className="text-neutral-200 font-semibold truncate">
                            {d.mapped_column || "unmapped"}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Plan Steps Sequence */}
                <div className="space-y-2">
                  <span className="text-[11px] font-mono text-neutral-400">
                    Execution Steps DAG ({plan.steps.length} steps):
                  </span>
                  <div className="space-y-2">
                    {plan.steps.map((st) => (
                      <div
                        key={st.step_id}
                        className="p-3 rounded border border-neutral-800 bg-[#141415] flex items-start gap-3 text-xs"
                      >
                        <div className="w-6 h-6 rounded bg-[#232325] text-neutral-300 font-mono font-semibold flex items-center justify-center shrink-0 text-[11px]">
                          {st.step_number}
                        </div>
                        <div className="flex-1 space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-neutral-200">
                              {st.description}
                            </span>
                            <span className="font-mono text-[10px] uppercase px-1.5 py-0.5 rounded bg-neutral-800 text-neutral-400">
                              {st.target_engine} · {st.operation_type}
                            </span>
                          </div>
                          <div className="text-[11px] text-neutral-400 font-mono">
                            Expected: {st.expected_output}
                          </div>
                          {st.depends_on.length > 0 && (
                            <div className="text-[10px] text-neutral-400 font-mono">
                              Depends on: {st.depends_on.join(", ")}
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Past Investigations Sidebar (1 col) */}
          <div className="space-y-3">
            <div className="text-xs font-semibold text-neutral-200 flex items-center justify-between">
              <span>Past Investigations ({history.length})</span>
              {historyLoading && <span className="text-[10px] text-neutral-400">loading...</span>}
            </div>

            {history.length === 0 ? (
              <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] text-center text-xs text-neutral-400">
                No investigations performed on this dataset yet.
              </div>
            ) : (
              <div className="space-y-2 max-h-[500px] overflow-y-auto">
                {history.map((inv) => (
                  <div
                    key={inv.investigation_id}
                    onClick={() => loadInvestigationDetails(inv.investigation_id)}
                    className="p-3 rounded-lg border border-neutral-800 bg-[#19191b] hover:bg-[#202023] cursor-pointer transition-colors space-y-2"
                  >
                    <div className="flex items-start justify-between gap-1">
                      <div className="text-xs font-medium text-neutral-200 line-clamp-2">
                        {inv.question}
                      </div>
                      {getStatusBadge(inv.status)}
                    </div>

                    <div className="flex items-center justify-between text-[11px] font-mono text-neutral-400">
                      <span>{inv.completed_steps}/{inv.step_count} steps</span>
                      <span>{inv.finding_count} findings</span>
                    </div>

                    <div className="text-[10px] text-neutral-400 font-mono">
                      {new Date(inv.created_at).toLocaleDateString(undefined, {
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* VIEW: EXECUTION TELEMETRY & FINDINGS */}
      {viewMode === "execution" && investigation && (
        <div className="space-y-6">
          {/* Header Summary Banner */}
          <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-neutral-200">Investigation Record</span>
                  {getStatusBadge(investigation.status)}
                </div>
                <h3 className="text-sm font-semibold text-neutral-100">&ldquo;{investigation.question}&rdquo;</h3>
              </div>

              {investigation.report && (
                <button
                  onClick={() => setViewMode("report")}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors shrink-0"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>View Full Executive Report</span>
                </button>
              )}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 border-t border-neutral-800/80 text-xs font-mono">
              <div>
                <span className="text-neutral-400 text-[11px]">Steps Completed</span>
                <div className="text-neutral-200 mt-0.5">
                  {investigation.step_records.filter((s) => s.status === "completed").length} of{" "}
                  {investigation.step_records.length}
                </div>
              </div>
              <div>
                <span className="text-neutral-400 text-[11px]">Evidence Pieces</span>
                <div className="text-neutral-200 mt-0.5">{investigation.evidence.length} collected</div>
              </div>
              <div>
                <span className="text-neutral-400 text-[11px]">Verified Findings</span>
                <div className="text-neutral-200 mt-0.5">{investigation.findings.length} findings</div>
              </div>
              <div>
                <span className="text-neutral-400 text-[11px]">Investigation ID</span>
                <div className="text-neutral-400 truncate mt-0.5" title={investigation.investigation_id}>
                  {investigation.investigation_id.slice(0, 12)}...
                </div>
              </div>
            </div>
          </div>

          {/* Telemetry Grid: Steps on Left, Evidence / Finding Inspector on Right */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Left: Step Telemetry Log */}
            <div className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden">
              <div className="p-3 border-b border-neutral-800 text-xs font-semibold text-neutral-200">
                Execution Telemetry Steps
              </div>
              <div className="p-3 space-y-2 max-h-[500px] overflow-y-auto">
                {investigation.step_records.map((step) => (
                  <div
                    key={step.step_id}
                    className="p-3 rounded border border-neutral-800/80 bg-[#141415] space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-neutral-400">Step {step.step_number}:</span>
                        <span className="font-semibold text-neutral-200 capitalize">
                          {step.operation_type.replace("_", " ")}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 font-mono text-[11px]">
                        {step.duration_ms !== null && step.duration_ms !== undefined && (
                          <span className="text-neutral-400">{step.duration_ms.toFixed(1)}ms</span>
                        )}
                        <span
                          className={`px-1.5 py-0.2 rounded uppercase text-[10px] ${
                            step.status === "completed"
                              ? "bg-emerald-950/60 text-emerald-300 border border-emerald-800"
                              : step.status === "failed"
                              ? "bg-rose-950/60 text-rose-300 border border-rose-800"
                              : "bg-neutral-800 text-neutral-400"
                          }`}
                        >
                          {step.status}
                        </span>
                      </div>
                    </div>

                    <div className="text-[11px] text-neutral-400 font-mono">
                      Engine: {step.target_engine} · Evidence IDs:{" "}
                      {step.evidence_ids && step.evidence_ids.length > 0
                        ? step.evidence_ids.join(", ")
                        : "none"}
                    </div>

                    {step.error_message && (
                      <div className="p-2 rounded bg-rose-950/20 border border-rose-900/50 text-rose-300 text-[11px] font-mono">
                        Error: {step.error_message}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Right: Verified Findings & Evidence Provenance */}
            <div className="space-y-4">
              {/* Findings List */}
              <div className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden">
                <div className="p-3 border-b border-neutral-800 text-xs font-semibold text-neutral-200">
                  Verified Insights &amp; Findings ({investigation.findings.length})
                </div>
                <div className="p-3 space-y-2.5 max-h-[260px] overflow-y-auto">
                  {investigation.findings.length === 0 ? (
                    <div className="text-xs text-neutral-400 py-6 text-center">
                      No findings generated for this investigation.
                    </div>
                  ) : (
                    investigation.findings.map((fnd) => (
                      <div
                        key={fnd.finding_id}
                        className="p-3 rounded border border-neutral-800/80 bg-[#141415] space-y-1.5 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-neutral-100">{fnd.title}</span>
                          <span
                            className={`font-mono text-[10px] uppercase px-1.5 py-0.5 rounded border ${
                              fnd.verification_status === "verified"
                                ? "bg-emerald-950/50 border-emerald-800 text-emerald-300"
                                : "bg-amber-950/50 border-amber-800 text-amber-300"
                            }`}
                          >
                            {fnd.verification_status}
                          </span>
                        </div>
                        <p className="text-neutral-300 text-[11px] leading-relaxed">
                          {fnd.description}
                        </p>
                        {fnd.supporting_evidence_ids.length > 0 && (
                          <div className="text-[10px] font-mono text-neutral-400 flex items-center gap-1.5 pt-1">
                            <span>Evidence IDs:</span>
                            {fnd.supporting_evidence_ids.map((eid) => (
                              <button
                                key={eid}
                                onClick={() => {
                                  const ev = investigation.evidence.find((e) => e.evidence_id === eid);
                                  if (ev) setSelectedEvidence(ev);
                                }}
                                className="underline hover:text-neutral-200"
                              >
                                {eid}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Evidence Inspector */}
              <div className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden">
                <div className="p-3 border-b border-neutral-800 text-xs font-semibold text-neutral-200 flex items-center justify-between">
                  <span>Supporting Evidence Records ({investigation.evidence.length})</span>
                  {selectedEvidence && (
                    <button
                      onClick={() => setSelectedEvidence(null)}
                      className="text-[11px] text-neutral-400 hover:text-neutral-200"
                    >
                      Clear selection
                    </button>
                  )}
                </div>
                <div className="p-3 space-y-2 max-h-[220px] overflow-y-auto">
                  {(selectedEvidence ? [selectedEvidence] : investigation.evidence).map((ev) => (
                    <div
                      key={ev.evidence_id}
                      className="p-2.5 rounded border border-neutral-800 bg-[#141415] text-xs font-mono space-y-1"
                    >
                      <div className="flex items-center justify-between text-neutral-200 font-semibold text-[11px]">
                        <span>{ev.evidence_id}</span>
                        <span className="text-neutral-400 uppercase text-[10px]">{ev.operation_type}</span>
                      </div>
                      <div className="text-[10px] text-neutral-400">
                        Formula / Computation: {ev.calculation_formula || "Standard statistical evaluation"}
                      </div>
                      <div className="text-[10px] text-neutral-400">
                        Sample Size: {ev.sample_size.toLocaleString()} · Columns: {ev.referenced_columns.join(", ")}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
