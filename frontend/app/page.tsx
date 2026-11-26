"use client";

import React, { useState, useEffect, useCallback } from "react";
import { listDatasets, getDatasetDetail, deleteDataset } from "@/lib/api";
import { DatasetMetadata, DatasetDetailResponse } from "@/types/api";
import { Sidebar } from "@/components/Sidebar";
import { DatasetUploadModal } from "@/components/DatasetUploadModal";
import { DatasetOverview } from "@/components/DatasetOverview";
import { DataExplorer } from "@/components/DataExplorer";
import { AnalyticsWorkspace } from "@/components/AnalyticsWorkspace";
import { MLWorkspace } from "@/components/MLWorkspace";
import { InvestigationWorkspace } from "@/components/InvestigationWorkspace";
import { SystemStatus } from "@/components/SystemStatus";
import {
  Database,
  UploadCloud,
  BrainCircuit,
  Trash2,
  FileSpreadsheet,
  BarChart3,
  ShieldCheck,
} from "lucide-react";
import { Squares } from "@/components/reactbits/Squares";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { ShinyText } from "@/components/reactbits/ShinyText";

type ActiveTab = "overview" | "explorer" | "analytics" | "ml" | "investigation";

export default function Home() {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string | null>(null);
  const [selectedDatasetDetail, setSelectedDatasetDetail] = useState<DatasetDetailResponse | null>(null);
  const [activeTab, setActiveTab] = useState<ActiveTab>("overview");
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [loadingDatasets, setLoadingDatasets] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchDatasets = useCallback(async () => {
    setLoadingDatasets(true);
    try {
      const res = await listDatasets();
      setDatasets(res.datasets);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load datasets.");
    } finally {
      setLoadingDatasets(false);
    }
  }, []);

  useEffect(() => {
    fetchDatasets();
  }, [fetchDatasets]);

  const loadDatasetDetail = useCallback(async (id: string) => {
    setSelectedDatasetId(id);
    setLoadingDetail(true);
    setError(null);
    try {
      const res = await getDatasetDetail(id);
      setSelectedDatasetDetail(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load dataset details.");
      setSelectedDatasetDetail(null);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  const handleDeleteDataset = async (id: string) => {
    try {
      await deleteDataset(id);
      setDatasets((prev) => prev.filter((d) => d.dataset_id !== id));
      if (selectedDatasetId === id) {
        setSelectedDatasetId(null);
        setSelectedDatasetDetail(null);
        setActiveTab("overview");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete dataset.");
    }
  };

  const handleUploadSuccess = (data: DatasetDetailResponse) => {
    setIsUploadOpen(false);
    setDatasets((prev) => [data.metadata, ...prev.filter((d) => d.dataset_id !== data.metadata.dataset_id)]);
    setSelectedDatasetId(data.metadata.dataset_id);
    setSelectedDatasetDetail(data);
    setActiveTab("overview");
  };

  return (
    <div className="flex h-screen bg-[#141415] text-neutral-100 overflow-hidden font-sans antialiased">
      {/* Left Navigation Sidebar */}
      <Sidebar
        datasets={datasets}
        selectedDatasetId={selectedDatasetId}
        onSelectDataset={(id) => loadDatasetDetail(id)}
        onOpenUploadModal={() => setIsUploadOpen(true)}
        onDeleteDataset={handleDeleteDataset}
        loading={loadingDatasets}
      />

      {/* Main Content Workspace Area */}
      <div className="flex-1 flex flex-col h-screen overflow-hidden">
        {/* Top Header Bar */}
        <header className="h-16 px-6 border-b border-neutral-800 bg-[#0f0f10] flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            {selectedDatasetDetail ? (
              <div className="flex items-center gap-2.5 min-w-0">
                <FileSpreadsheet className="w-5 h-5 text-neutral-400 shrink-0" />
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm text-neutral-100 truncate" title={selectedDatasetDetail.metadata.original_filename}>
                      {selectedDatasetDetail.metadata.original_filename}
                    </span>
                    <span className="text-[10px] font-mono uppercase px-1.5 py-0.2 rounded bg-neutral-800 text-neutral-400">
                      {selectedDatasetDetail.metadata.file_format}
                    </span>
                  </div>
                  <div className="text-[11px] font-mono text-neutral-400">
                    {selectedDatasetDetail.metadata.row_count.toLocaleString()} rows · {selectedDatasetDetail.metadata.column_count} cols
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <span className="font-semibold text-sm text-neutral-100">AnalytIQ Workspace</span>
                <span className="text-xs font-mono px-2 py-0.5 rounded bg-neutral-800 text-neutral-400 border border-neutral-700/80">
                  Sprint 6 · Product Integration
                </span>
              </div>
            )}
          </div>

          {/* Right Header Navigation & Actions */}
          <div className="flex items-center gap-3">
            {selectedDatasetDetail ? (
              <div className="flex items-center gap-1 bg-[#141415] border border-neutral-800 rounded-lg p-1 text-xs">
                <button
                  onClick={() => setActiveTab("overview")}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    activeTab === "overview"
                      ? "bg-[#232325] text-neutral-100 shadow-sm"
                      : "text-neutral-400 hover:text-neutral-200"
                  }`}
                >
                  Overview
                </button>
                <button
                  onClick={() => setActiveTab("explorer")}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    activeTab === "explorer"
                      ? "bg-[#232325] text-neutral-100 shadow-sm"
                      : "text-neutral-400 hover:text-neutral-200"
                  }`}
                >
                  Raw Data
                </button>
                <button
                  onClick={() => setActiveTab("analytics")}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    activeTab === "analytics"
                      ? "bg-[#232325] text-neutral-100 shadow-sm"
                      : "text-neutral-400 hover:text-neutral-200"
                  }`}
                >
                  Analytics
                </button>
                <button
                  onClick={() => setActiveTab("ml")}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    activeTab === "ml"
                      ? "bg-[#232325] text-neutral-100 shadow-sm"
                      : "text-neutral-400 hover:text-neutral-200"
                  }`}
                >
                  ML Engine
                </button>
                <button
                  onClick={() => setActiveTab("investigation")}
                  className={`px-3 py-1.5 rounded-md font-semibold transition-colors flex items-center gap-1.5 ${
                    activeTab === "investigation"
                      ? "bg-neutral-100 text-neutral-900 shadow-sm"
                      : "text-neutral-300 hover:text-neutral-100"
                  }`}
                >
                  <BrainCircuit className="w-3.5 h-3.5" />
                  <span>Investigate</span>
                </button>
              </div>
            ) : (
              <button
                onClick={() => setIsUploadOpen(true)}
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors"
              >
                <UploadCloud className="w-4 h-4" />
                <span>Upload Dataset</span>
              </button>
            )}
          </div>
        </header>

        {/* Scrollable Viewport Body */}
        <main className="flex-1 overflow-y-auto p-6">
          {error && (
            <div className="mb-6 p-3 rounded-lg border border-rose-900/50 bg-rose-950/20 text-rose-300 text-xs">
              {error}
            </div>
          )}

          {loadingDetail ? (
            <div className="h-64 flex flex-col items-center justify-center text-xs text-neutral-400 space-y-2">
              <div className="w-5 h-5 border-2 border-neutral-600 border-t-neutral-200 rounded-full animate-spin" />
              <span>Loading dataset schema and profile...</span>
            </div>
          ) : selectedDatasetDetail ? (
            <div>
              {activeTab === "overview" && (
                <DatasetOverview
                  dataset={selectedDatasetDetail}
                  onNavigateToExplorer={() => setActiveTab("explorer")}
                  onNavigateToAnalytics={() => setActiveTab("analytics")}
                  onNavigateToInvestigation={() => setActiveTab("investigation")}
                />
              )}
              {activeTab === "explorer" && (
                <DataExplorer datasetId={selectedDatasetDetail.metadata.dataset_id} />
              )}
              {activeTab === "analytics" && (
                <AnalyticsWorkspace dataset={selectedDatasetDetail} />
              )}
              {activeTab === "ml" && (
                <MLWorkspace dataset={selectedDatasetDetail} />
              )}
              {activeTab === "investigation" && (
                <InvestigationWorkspace dataset={selectedDatasetDetail} />
              )}
            </div>
          ) : (
            /* Landing Dashboard */
            <div className="max-w-5xl mx-auto space-y-8 py-4">
              {/* Hero Banner */}
              <div className="relative overflow-hidden p-8 rounded-xl border border-neutral-800 bg-[#19191b] space-y-4">
                <div className="absolute inset-0 pointer-events-auto opacity-70">
                  <Squares
                    speed={0.25}
                    squareSize={38}
                    direction="diagonal"
                    borderColor="#232326"
                    hoverFillColor="#2a2a2e"
                  />
                </div>
                <div className="relative z-10 space-y-4">
                  <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded bg-[#141415]/90 border border-neutral-800 text-[11px] font-mono text-neutral-400 backdrop-blur-sm">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 inline-block animate-pulse"></span>
                    <ShinyText text="AnalytIQ Core Operational" speed={4} />
                  </div>
                  <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-neutral-100 max-w-3xl">
                    Autonomous Data Investigation &amp; Statistical Verification
                  </h1>
                  <p className="text-sm text-neutral-400 leading-relaxed max-w-2xl">
                    Formulate natural language analytical hypotheses. AnalytIQ compiles deterministic query DAGs, runs statistical comparisons and ML anomaly models, and generates evidence-backed reports.
                  </p>
                  <div className="pt-2 flex items-center gap-3">
                    <button
                      onClick={() => setIsUploadOpen(true)}
                      className="flex items-center gap-2 px-4 py-2 text-xs font-semibold rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors shadow-sm"
                    >
                      <UploadCloud className="w-4 h-4" />
                      <span>Upload CSV or XLSX Dataset</span>
                    </button>
                  </div>
                </div>
              </div>

              {/* Core Engine Pillars */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <SpotlightCard
                  className="p-4 rounded-xl border border-neutral-800 bg-[#19191b] space-y-2.5"
                  spotlightColor="rgba(255, 255, 255, 0.05)"
                >
                  <div className="w-7 h-7 rounded-lg bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400">
                    <BarChart3 className="w-4 h-4" />
                  </div>
                  <div className="text-sm font-semibold text-neutral-200">
                    Deterministic Analytics
                  </div>
                  <p className="text-xs text-neutral-400 leading-relaxed">
                    DuckDB-compiled aggregations, group rankings, Pearson/Spearman correlations, and distribution profiling with statistical caveat warnings.
                  </p>
                </SpotlightCard>

                <SpotlightCard
                  className="p-4 rounded-xl border border-neutral-800 bg-[#19191b] space-y-2.5"
                  spotlightColor="rgba(255, 255, 255, 0.05)"
                >
                  <div className="w-7 h-7 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
                    <BrainCircuit className="w-4 h-4" />
                  </div>
                  <div className="text-sm font-semibold text-neutral-200">
                    Unsupervised ML Engine
                  </div>
                  <p className="text-xs text-neutral-400 leading-relaxed">
                    Isolation Forest anomaly scoring with heuristic feature rankings, and k-means clustering evaluated with silhouette validity checks.
                  </p>
                </SpotlightCard>

                <SpotlightCard
                  className="p-4 rounded-xl border border-neutral-800 bg-[#19191b] space-y-2.5"
                  spotlightColor="rgba(255, 255, 255, 0.05)"
                >
                  <div className="w-7 h-7 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
                    <ShieldCheck className="w-4 h-4" />
                  </div>
                  <div className="text-sm font-semibold text-neutral-200">
                    Autonomous Verification
                  </div>
                  <p className="text-xs text-neutral-400 leading-relaxed">
                    Multi-step analytical DAG execution from natural-language queries, verified against deterministic ground-truth calculation outputs.
                  </p>
                </SpotlightCard>
              </div>

              {/* Uploaded Datasets Table / Cards */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
                    Uploaded Datasets ({datasets.length})
                  </h2>
                  <span className="text-[11px] text-neutral-400">
                    Select a dataset to begin exploration and analysis
                  </span>
                </div>

                {datasets.length === 0 ? (
                  <div className="p-8 rounded-lg border border-neutral-800 bg-[#19191b] text-center space-y-3">
                    <Database className="w-8 h-8 mx-auto text-neutral-400" />
                    <div className="text-sm font-medium text-neutral-200">No datasets found</div>
                    <p className="text-xs text-neutral-400 max-w-sm mx-auto">
                      Upload your tabular dataset to inspect column distributions, compute correlations, run ML clustering, or initiate an autonomous investigation.
                    </p>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                    {datasets.map((ds) => (
                      <SpotlightCard
                        key={ds.dataset_id}
                        onClick={() => loadDatasetDetail(ds.dataset_id)}
                        className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] cursor-pointer space-y-3 group"
                        spotlightColor="rgba(255, 255, 255, 0.06)"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="text-sm font-semibold text-neutral-200 truncate group-hover:text-white" title={ds.original_filename}>
                              {ds.original_filename}
                            </div>
                            <div className="text-[11px] font-mono text-neutral-400 mt-0.5">
                              Uploaded {new Date(ds.upload_timestamp).toLocaleDateString()}
                            </div>
                          </div>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleDeleteDataset(ds.dataset_id);
                            }}
                            className="text-neutral-400 hover:text-rose-400 p-1 opacity-0 group-hover:opacity-100 transition-opacity"
                            title="Delete dataset"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>

                        <div className="pt-2 border-t border-neutral-800/80 grid grid-cols-3 gap-2 text-center text-xs font-mono">
                          <div className="p-1.5 rounded bg-[#141415]">
                            <div className="text-[10px] text-neutral-400">Rows</div>
                            <div className="font-semibold text-neutral-200 mt-0.5">
                              {ds.row_count.toLocaleString()}
                            </div>
                          </div>
                          <div className="p-1.5 rounded bg-[#141415]">
                            <div className="text-[10px] text-neutral-400">Cols</div>
                            <div className="font-semibold text-neutral-200 mt-0.5">
                              {ds.column_count}
                            </div>
                          </div>
                          <div className="p-1.5 rounded bg-[#141415]">
                            <div className="text-[10px] text-neutral-400">Format</div>
                            <div className="font-semibold text-neutral-200 mt-0.5 uppercase">
                              {ds.file_format}
                            </div>
                          </div>
                        </div>
                      </SpotlightCard>
                    ))}
                  </div>
                )}
              </div>

              {/* System Connectivity */}
              <div className="space-y-4 pt-4 border-t border-neutral-800/80">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
                  System Architecture &amp; Connectivity
                </h2>
                <SystemStatus />
              </div>
            </div>
          )}
        </main>
      </div>

      {/* Dataset Upload Modal */}
      <DatasetUploadModal
        isOpen={isUploadOpen}
        onClose={() => setIsUploadOpen(false)}
        onSuccess={handleUploadSuccess}
      />
    </div>
  );
}
