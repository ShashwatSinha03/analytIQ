"use client";

import React, { useEffect, useMemo, useState } from "react";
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
  EvidenceRecord,
} from "@/types/api";
import {
  BrainCircuit,
  Play,
  AlertTriangle,
  FileText,
  ArrowRight,
  CheckCircle2,
  XCircle,
  Loader2,
  GitBranch,
} from "lucide-react";
import { InvestigationReportView } from "./InvestigationReportView";
import { SlidingTabs, TabOption } from "@/components/ui/SlidingTabs";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { InspectorDrawer } from "@/components/ui/InspectorDrawer";

interface InvestigationWorkspaceProps {
  dataset: DatasetDetailResponse;
  initialInvestigationId?: string | null;
}

type InvestigationViewMode = "setup" | "execution" | "report";

export function InvestigationWorkspace({
  dataset,
  initialInvestigationId,
}: InvestigationWorkspaceProps) {
  const { metadata, profile } = dataset;

  const [question, setQuestion] = useState("");
  const [planningLoading, setPlanningLoading] = useState(false);
  const [planningError, setPlanningError] = useState<string | null>(null);
  const [plan, setPlan] = useState<InvestigationPlan | null>(null);

  const [executing, setExecuting] = useState(false);
  const [executionError, setExecutionError] = useState<string | null>(null);
  const [investigation, setInvestigation] = useState<InvestigationRecord | null>(
    null
  );

  const [history, setHistory] = useState<InvestigationSummaryResponse[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const [viewMode, setViewMode] = useState<InvestigationViewMode>("setup");
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceRecord | null>(
    null
  );

  const suggestedQuestions = useMemo(() => {
    const numCol =
      profile.columns.find(
        (c) => c.inferred_type === "numeric" && !c.candidate_identifier
      )?.name ??
      profile.columns.find((c) => c.inferred_type === "numeric")?.name ??
      "value";
    const catCol =
      profile.columns.find((c) => c.inferred_type === "categorical")?.name ??
      "category";
    const dateCol = profile.columns.find(
      (c) => c.inferred_type === "datetime" || c.candidate_datetime
    )?.name;

    const suggestions = [
      `Which ${catCol} segments drive the highest and lowest ${numCol}, and are there anomalous outliers?`,
      `What variables correlate most strongly with ${numCol} across this dataset?`,
    ];
    if (dateCol) {
      suggestions.push(
        `How did ${numCol} trend over ${dateCol}, and which segments changed most?`
      );
    }
    return suggestions;
  }, [profile.columns]);

  const loadHistory = async () => {
    setHistoryLoading(true);
    try {
      const res = await listDatasetInvestigations(metadata.dataset_id);
      setHistory(res);
    } catch {
      // Non-fatal if history endpoint is temporarily empty/unavailable
    } finally {
      setHistoryLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, [metadata.dataset_id]);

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
      setExecutionError(
        err instanceof Error ? err.message : "Failed to load investigation."
      );
    }
  };

  useEffect(() => {
    if (initialInvestigationId) {
      loadInvestigationDetails(initialInvestigationId);
    }
  }, [initialInvestigationId]);

  const handleCompilePlan = async () => {
    if (!question.trim()) return;
    setPlanningLoading(true);
    setPlanningError(null);
    setPlan(null);
    setInvestigation(null);
    setViewMode("setup");

    try {
      const res = await generateInvestigationPlan(
        metadata.dataset_id,
        question.trim()
      );
      setPlan(res.plan);
    } catch (err: unknown) {
      setPlanningError(
        err instanceof Error
          ? err.message
          : "Failed to compile investigation plan."
      );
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
      setExecutionError(
        err instanceof Error ? err.message : "Failed to execute investigation."
      );
    } finally {
      setExecuting(false);
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "completed":
        return (
          <span className="px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 font-mono text-[10px] uppercase">
            Completed
          </span>
        );
      case "partially_completed":
        return (
          <span className="px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 font-mono text-[10px] uppercase">
            Partial
          </span>
        );
      case "failed":
        return (
          <span className="px-2 py-0.5 rounded bg-rose-500/10 border border-rose-500/30 text-rose-300 font-mono text-[10px] uppercase">
            Failed
          </span>
        );
      case "running":
        return (
          <span className="px-2 py-0.5 rounded bg-indigo-500/15 border border-indigo-400/30 text-indigo-300 font-mono text-[10px] uppercase animate-pulse motion-reduce:animate-none">
            Executing
          </span>
        );
      default:
        return (
          <span className="px-2 py-0.5 rounded cred-well text-[#A1A1AA] font-mono text-[10px] uppercase">
            {status}
          </span>
        );
    }
  };

  const subTabs: TabOption<InvestigationViewMode>[] = useMemo(() => {
    const base: TabOption<InvestigationViewMode>[] = [
      { id: "setup", label: "Question & DAG Plan" },
      { id: "execution", label: "Telemetry & Evidence" },
    ];
    if (investigation?.report) {
      base.push({
        id: "report",
        label: "Executive Report",
        icon: <FileText className="w-3.5 h-3.5" />,
        accent: true,
      });
    }
    return base;
  }, [investigation?.report]);

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-white/[0.07] pb-3.5">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-500/10 border border-indigo-400/20 flex items-center justify-center text-indigo-400">
            <BrainCircuit className="w-4 h-4" />
          </div>
          <div>
            <h2 className="font-display text-sm font-bold text-[#F4F4F6]">
              Autonomous Investigation Studio
            </h2>
            <p className="text-[11px] font-mono text-[#71717A]">
              Compiled analytical DAGs · Bound evidence verification
            </p>
          </div>
        </div>

        {investigation && (
          <SlidingTabs
            tabs={subTabs}
            activeTab={viewMode}
            onChange={(v) => setViewMode(v)}
            size="sm"
            ariaLabel="Investigation view selector"
          />
        )}
      </div>

      {/* EXECUTIVE REPORT VIEW */}
      {viewMode === "report" && investigation?.report && (
        <InvestigationReportView
          report={investigation.report}
          onBackToTelemetry={() => setViewMode("execution")}
        />
      )}

      {/* SETUP & PLANNING VIEW */}
      {(viewMode === "setup" || (!investigation && viewMode === "execution")) && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-4">
            <div className="p-5 rounded-xl cred-card space-y-3.5">
              <div className="flex items-center justify-between">
                <label className="font-display text-xs font-bold text-[#F4F4F6]">
                  Root-Cause / Analytical Question
                </label>
                <span className="text-[10px] font-mono text-[#71717A]">
                  Max 500 chars
                </span>
              </div>

              <textarea
                rows={3}
                maxLength={500}
                placeholder="e.g. Which customer segments drive variance in revenue and what metrics correlate strongly?"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                className="w-full text-xs p-3.5 rounded-xl cred-well text-[#F4F4F6] placeholder-[#71717A] focus:outline-none leading-relaxed font-sans"
              />

              {/* Schema-Aware Prompt Chips */}
              <div className="flex flex-wrap gap-1.5">
                {suggestedQuestions.map((sq, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => setQuestion(sq)}
                    className="text-left text-[11px] px-2.5 py-1 rounded-md cred-well text-[#A1A1AA] hover:text-[#F4F4F6] hover:border-white/20 transition-colors truncate max-w-full"
                    title={sq}
                  >
                    &ldquo;{sq}&rdquo;
                  </button>
                ))}
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2 border-t border-white/[0.06]">
                <span className="text-[11px] font-mono text-[#71717A]">
                  Executes deterministic DuckDB &amp; SciPy verification steps.
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handleCompilePlan}
                    disabled={planningLoading || executing || !question.trim()}
                    className="px-3.5 py-2 text-xs font-medium rounded-lg cred-well text-[#D4D4D8] hover:text-white hover:border-white/20 transition-colors tactile-btn disabled:opacity-45"
                  >
                    {planningLoading ? "Compiling DAG..." : "Preview Plan"}
                  </button>
                  <button
                    type="button"
                    onClick={handleExecuteInvestigation}
                    disabled={executing || !question.trim()}
                    className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff] transition-all tactile-btn disabled:opacity-45"
                  >
                    {executing ? (
                      <>
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        <span>Investigating...</span>
                      </>
                    ) : (
                      <>
                        <Play className="w-3.5 h-3.5 fill-current" />
                        <span>Run Investigation</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>

            {planningError && (
              <div
                role="alert"
                className="p-3.5 rounded-xl border border-rose-500/30 bg-rose-950/25 text-rose-300 text-xs flex items-center gap-2"
              >
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{planningError}</span>
              </div>
            )}

            {executionError && (
              <div
                role="alert"
                className="p-3.5 rounded-xl border border-rose-500/30 bg-rose-950/25 text-rose-300 text-xs flex items-center gap-2"
              >
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{executionError}</span>
              </div>
            )}

            {/* Compiled Plan Preview */}
            {plan && (
              <div className="p-5 rounded-xl cred-card space-y-4 animate-fade-up">
                <div className="flex items-center justify-between border-b border-white/[0.07] pb-3.5">
                  <div>
                    <h3 className="font-display text-sm font-bold text-[#F4F4F6]">
                      Compiled Execution DAG
                    </h3>
                    <div className="text-[11px] text-[#A1A1AA] mt-0.5 font-mono">
                      Intent:{" "}
                      <span className="text-indigo-300 capitalize">
                        {plan.intent.replace(/_/g, " ")}
                      </span>{" "}
                      · Confidence: {(plan.confidence * 100).toFixed(0)}%
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={handleExecuteInvestigation}
                    disabled={executing}
                    className="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 text-[#070709] tactile-btn"
                  >
                    Execute DAG
                  </button>
                </div>

                {plan.requires_clarification && plan.clarification && (
                  <div className="p-3.5 rounded-xl border border-amber-500/30 bg-amber-950/20 text-xs text-amber-200 space-y-2">
                    <div className="font-semibold flex items-center gap-1.5">
                      <AlertTriangle className="w-4 h-4 text-amber-400" />
                      <span>Disambiguation Recommended</span>
                    </div>
                    <p className="text-[11px] text-amber-200/90">
                      {plan.clarification.question}
                    </p>
                    {plan.clarification.candidates.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {plan.clarification.candidates.map((cand, idx) => (
                          <button
                            key={idx}
                            type="button"
                            onClick={() =>
                              setQuestion((q) => `${q.trim()} (focus on ${cand})`)
                            }
                            className="font-mono text-[10px] px-2 py-0.5 rounded bg-amber-500/15 hover:bg-amber-500/25 border border-amber-400/30 text-amber-200 transition-colors"
                          >
                            + {cand}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {((plan.mapped_metrics && plan.mapped_metrics.length > 0) ||
                  (plan.mapped_dimensions && plan.mapped_dimensions.length > 0)) && (
                  <div className="space-y-2 text-xs">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                      Semantic Column Traceability
                    </span>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {plan.mapped_metrics?.map((m, idx) => (
                        <div
                          key={`metric-${idx}`}
                          className="p-2.5 rounded-lg cred-well flex items-center justify-between text-[11px] font-mono"
                        >
                          <span className="text-[#A1A1AA] truncate">
                            &ldquo;{m.user_term}&rdquo;
                          </span>
                          <ArrowRight className="w-3 h-3 text-sky-400 shrink-0 mx-1.5" />
                          <span className="text-[#F4F4F6] font-semibold truncate">
                            {m.mapped_column || "unmapped"}
                          </span>
                        </div>
                      ))}
                      {plan.mapped_dimensions?.map((d, idx) => (
                        <div
                          key={`dim-${idx}`}
                          className="p-2.5 rounded-lg cred-well flex items-center justify-between text-[11px] font-mono"
                        >
                          <span className="text-[#A1A1AA] truncate">
                            &ldquo;{d.user_term}&rdquo;
                          </span>
                          <ArrowRight className="w-3 h-3 text-emerald-400 shrink-0 mx-1.5" />
                          <span className="text-[#F4F4F6] font-semibold truncate">
                            {d.mapped_column || "unmapped"}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Connected Visual DAG Timeline */}
                <div className="space-y-2">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717A] flex items-center gap-1.5">
                    <GitBranch className="w-3 h-3" />
                    DAG Execution Pipeline ({plan.steps.length} nodes)
                  </span>
                  <div className="relative pl-5 space-y-2.5 before:content-[''] before:absolute before:left-[11px] before:top-3 before:bottom-3 before:w-px before:bg-white/10">
                    {plan.steps.map((st) => (
                      <div
                        key={st.step_id}
                        className="relative p-3.5 rounded-xl cred-well text-xs space-y-1.5"
                      >
                        <span
                          aria-hidden="true"
                          className="absolute -left-[18px] top-4 w-3.5 h-3.5 rounded-full bg-[#18181E] border border-indigo-400/60 flex items-center justify-center text-[8px] font-mono text-indigo-300"
                        >
                          {st.step_number}
                        </span>
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#F4F4F6]">
                            {st.description}
                          </span>
                          <span className="font-mono text-[10px] uppercase px-2 py-0.5 rounded bg-white/5 border border-white/[0.08] text-[#A1A1AA] shrink-0">
                            {st.target_engine} · {st.operation_type}
                          </span>
                        </div>
                        <div className="text-[11px] text-[#A1A1AA] font-mono">
                          Expected: {st.expected_output}
                        </div>
                        {st.depends_on.length > 0 && (
                          <div className="text-[10px] text-[#71717A] font-mono">
                            Depends on: {st.depends_on.join(", ")}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Past Investigations Sidebar */}
          <div className="space-y-3">
            <div className="text-[11px] font-mono uppercase tracking-wider text-[#A1A1AA] flex items-center justify-between">
              <span>Past Investigations ({history.length})</span>
              {historyLoading && (
                <span className="text-[10px] text-[#71717A]">syncing...</span>
              )}
            </div>

            {history.length === 0 ? (
              <div className="p-6 rounded-xl cred-surface text-center text-xs text-[#71717A]">
                No archived investigations for this dataset yet.
              </div>
            ) : (
              <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
                {history.map((inv) => (
                  <SpotlightCard
                    key={inv.investigation_id}
                    interactive
                    onClick={() => loadInvestigationDetails(inv.investigation_id)}
                    className="!p-3.5 cursor-pointer space-y-2"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="text-xs font-medium text-[#F4F4F6] line-clamp-2">
                        {inv.question}
                      </div>
                      {getStatusBadge(inv.status)}
                    </div>
                    <div className="flex items-center justify-between text-[11px] font-mono text-[#A1A1AA] tabular-nums">
                      <span>
                        {inv.completed_steps}/{inv.step_count} steps
                      </span>
                      <span>{inv.finding_count} findings</span>
                    </div>
                    <div className="text-[10px] text-[#71717A] font-mono">
                      {new Date(inv.created_at).toLocaleDateString(undefined, {
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </div>
                  </SpotlightCard>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* EXECUTION TELEMETRY & FINDINGS VIEW */}
      {viewMode === "execution" && investigation && (
        <div className="space-y-6 animate-fade-up">
          <div className="p-5 rounded-xl cred-card space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                    Investigation Record
                  </span>
                  {getStatusBadge(investigation.status)}
                </div>
                <h3 className="font-display text-base font-bold text-[#F4F4F6]">
                  &ldquo;{investigation.question}&rdquo;
                </h3>
              </div>

              {investigation.report && (
                <button
                  type="button"
                  onClick={() => setViewMode("report")}
                  className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 text-[#070709] shadow-[inset_0_1px_0_#ffffff] tactile-btn shrink-0"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>Open Executive Report</span>
                </button>
              )}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-white/[0.07] text-xs font-mono">
              <div className="p-2.5 rounded-lg cred-well">
                <span className="text-[#71717A] text-[10px] uppercase">
                  Steps Completed
                </span>
                <div className="text-[#F4F4F6] font-semibold mt-0.5 tabular-nums">
                  {
                    investigation.step_records.filter(
                      (s) => s.status === "completed"
                    ).length
                  }{" "}
                  / {investigation.step_records.length}
                </div>
              </div>
              <div className="p-2.5 rounded-lg cred-well">
                <span className="text-[#71717A] text-[10px] uppercase">
                  Evidence Records
                </span>
                <div className="text-sky-400 font-semibold mt-0.5 tabular-nums">
                  {investigation.evidence.length} bound
                </div>
              </div>
              <div className="p-2.5 rounded-lg cred-well">
                <span className="text-[#71717A] text-[10px] uppercase">
                  Verified Findings
                </span>
                <div className="text-emerald-400 font-semibold mt-0.5 tabular-nums">
                  {investigation.findings.length} insights
                </div>
              </div>
              <div className="p-2.5 rounded-lg cred-well">
                <span className="text-[#71717A] text-[10px] uppercase">
                  Investigation ID
                </span>
                <div
                  className="text-[#A1A1AA] truncate mt-0.5"
                  title={investigation.investigation_id}
                >
                  {investigation.investigation_id.slice(0, 12)}...
                </div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {/* Connected DAG Telemetry */}
            <div className="rounded-xl cred-surface overflow-hidden">
              <div className="p-4 border-b border-white/[0.07] flex items-center justify-between">
                <span className="font-display text-xs font-bold text-[#F4F4F6]">
                  Live DAG Step Telemetry
                </span>
                <span className="text-[10px] font-mono text-[#71717A]">
                  Click evidence IDs to inspect
                </span>
              </div>
              <div className="p-4 pl-8 relative space-y-3 max-h-[540px] overflow-y-auto before:content-[''] before:absolute before:left-[22px] before:top-6 before:bottom-6 before:w-px before:bg-white/10">
                {investigation.step_records.map((step) => (
                  <div
                    key={step.step_id}
                    className={`relative p-3.5 rounded-xl cred-well space-y-2 text-xs ${
                      step.status === "running"
                        ? "border-indigo-400/50"
                        : step.status === "failed"
                        ? "border-rose-500/40"
                        : ""
                    }`}
                  >
                    <span
                      aria-hidden="true"
                      className="absolute -left-[22px] top-4 bg-[#0C0C0F] rounded-full"
                    >
                      {step.status === "completed" ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                      ) : step.status === "failed" ? (
                        <XCircle className="w-4 h-4 text-rose-400" />
                      ) : (
                        <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />
                      )}
                    </span>

                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[#71717A]">
                          #{step.step_number}
                        </span>
                        <span className="font-semibold text-[#F4F4F6] capitalize">
                          {step.operation_type.replace(/_/g, " ")}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 font-mono text-[11px] tabular-nums">
                        {step.duration_ms !== null &&
                          step.duration_ms !== undefined && (
                            <span className="text-emerald-400">
                              {step.duration_ms.toFixed(1)} ms
                            </span>
                          )}
                        <span className="px-1.5 py-0.2 rounded bg-white/5 text-[#A1A1AA] uppercase text-[10px]">
                          {step.target_engine}
                        </span>
                      </div>
                    </div>

                    {step.evidence_ids && step.evidence_ids.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-mono">
                        <span className="text-[#71717A]">Evidence:</span>
                        {step.evidence_ids.map((eid) => (
                          <button
                            key={eid}
                            type="button"
                            onClick={() => {
                              const ev = investigation.evidence.find(
                                (e) => e.evidence_id === eid
                              );
                              if (ev) setSelectedEvidence(ev);
                            }}
                            className="px-2 py-0.5 rounded bg-sky-500/10 hover:bg-sky-500/20 border border-sky-400/25 text-sky-300 transition-colors"
                          >
                            {eid}
                          </button>
                        ))}
                      </div>
                    )}

                    {step.error_message && (
                      <div className="p-2 rounded bg-rose-950/30 border border-rose-500/30 text-rose-300 text-[11px] font-mono">
                        {step.error_message}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Verified Insights */}
            <div className="rounded-xl cred-surface overflow-hidden">
              <div className="p-4 border-b border-white/[0.07] flex items-center justify-between">
                <span className="font-display text-xs font-bold text-[#F4F4F6]">
                  Verified Findings ({investigation.findings.length})
                </span>
                <span className="text-[10px] font-mono text-[#71717A]">
                  Provenance-checked
                </span>
              </div>
              <div className="p-4 space-y-3 max-h-[540px] overflow-y-auto">
                {investigation.findings.length === 0 ? (
                  <div className="text-xs text-[#71717A] py-10 text-center">
                    No findings generated for this investigation.
                  </div>
                ) : (
                  investigation.findings.map((fnd) => (
                    <div
                      key={fnd.finding_id}
                      className="p-4 rounded-xl cred-well space-y-2 text-xs"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-display font-bold text-[#F4F4F6]">
                          {fnd.title}
                        </span>
                        <span
                          className={`font-mono text-[10px] uppercase px-2 py-0.5 rounded border shrink-0 ${
                            fnd.verification_status === "verified"
                              ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                              : "bg-amber-500/10 border-amber-500/30 text-amber-300"
                          }`}
                        >
                          {fnd.verification_status}
                        </span>
                      </div>
                      <p className="text-[#D4D4D8] text-[11px] leading-relaxed">
                        {fnd.description}
                      </p>
                      {fnd.supporting_evidence_ids.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[10px] font-mono">
                          <span className="text-[#71717A]">Verify:</span>
                          {fnd.supporting_evidence_ids.map((eid) => (
                            <button
                              key={eid}
                              type="button"
                              onClick={() => {
                                const ev = investigation.evidence.find(
                                  (e) => e.evidence_id === eid
                                );
                                if (ev) setSelectedEvidence(ev);
                              }}
                              className="px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 border border-white/10 text-[#F4F4F6] transition-colors"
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
          </div>
        </div>
      )}

      {/* Evidence Provenance Inspector Drawer */}
      <InspectorDrawer
        isOpen={Boolean(selectedEvidence)}
        onClose={() => setSelectedEvidence(null)}
        title={`Evidence ${selectedEvidence?.evidence_id ?? ""}`}
        subtitle={
          selectedEvidence
            ? `${selectedEvidence.result_provenance || "deterministic_engine"} · N = ${(selectedEvidence.sample_size ?? 0).toLocaleString()}`
            : undefined
        }
        badge={
          selectedEvidence && (
            <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded cred-well text-sky-400">
              {selectedEvidence.operation_type}
            </span>
          )
        }
      >
        {selectedEvidence && (
          <div className="space-y-4 text-xs font-mono">
            <div className="p-3.5 rounded-xl cred-well space-y-1">
              <div className="text-[10px] uppercase text-[#71717A]">
                Provenance &amp; Duration
              </div>
              <div className="text-[#F4F4F6]">
                {selectedEvidence.result_provenance || "deterministic_engine"} ·{" "}
                {typeof selectedEvidence.execution_duration_ms === "number"
                  ? `${selectedEvidence.execution_duration_ms.toFixed(1)} ms`
                  : "—"}
              </div>
            </div>

            <div className="p-3.5 rounded-xl cred-well space-y-1">
              <div className="text-[10px] uppercase text-[#71717A]">
                Referenced Columns
              </div>
              <div className="text-sky-300">
                {(selectedEvidence.referenced_columns ?? []).join(", ") || "All columns"}
              </div>
            </div>

            <div className="p-3.5 rounded-xl cred-well space-y-2">
              <div className="text-[10px] uppercase text-[#71717A]">
                Result Snapshot
              </div>
              <pre className="text-[11px] text-[#D4D4D8] overflow-x-auto whitespace-pre-wrap break-words">
                {JSON.stringify(selectedEvidence.result_summary, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </InspectorDrawer>
    </div>
  );
}
