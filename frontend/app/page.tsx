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
import { SlidingTabs, TabOption } from "@/components/ui/SlidingTabs";
import { OverviewSkeleton } from "@/components/ui/Skeleton";
import { CommandPalette, CommandTab } from "@/components/ui/CommandPalette";
import { BrandLogo } from "@/components/ui/BrandLogo";
import {
  Database,
  UploadCloud,
  BrainCircuit,
  Trash2,
  FileSpreadsheet,
  BarChart3,
  ShieldCheck,
  Menu,
  Search,
  LayoutGrid,
  Table2,
  Cpu,
  ArrowUpRight,
} from "lucide-react";
import { Squares } from "@/components/reactbits/Squares";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { ShinyText } from "@/components/reactbits/ShinyText";

type ActiveTab = "overview" | "explorer" | "analytics" | "ml" | "investigation";

export default function Home() {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string | null>(null);
  const [selectedDatasetDetail, setSelectedDatasetDetail] =
    useState<DatasetDetailResponse | null>(null);
  const [activeTab, setActiveTab] = useState<ActiveTab>("overview");
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [droppedFile, setDroppedFile] = useState<File | null>(null);
  const [heroDragging, setHeroDragging] = useState(false);
  const [loadingDatasets, setLoadingDatasets] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [inspectColumnName, setInspectColumnName] = useState<string | null>(null);
  const [analyticsFilterPrefill, setAnalyticsFilterPrefill] = useState<string | null>(null);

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

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const loadDatasetDetail = useCallback(async (id: string) => {
    setSelectedDatasetId(id);
    setLoadingDetail(true);
    setError(null);
    setInspectColumnName(null);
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
    setDroppedFile(null);
    setDatasets((prev) => [
      data.metadata,
      ...prev.filter((d) => d.dataset_id !== data.metadata.dataset_id),
    ]);
    setSelectedDatasetId(data.metadata.dataset_id);
    setSelectedDatasetDetail(data);
    setActiveTab("overview");
  };

  const handleHeroDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setHeroDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setDroppedFile(e.dataTransfer.files[0]);
      setIsUploadOpen(true);
    }
  };

  const workspaceTabs: TabOption<ActiveTab>[] = [
    { id: "overview", label: "Overview", icon: <LayoutGrid className="w-3.5 h-3.5" /> },
    { id: "explorer", label: "Raw Data", icon: <Table2 className="w-3.5 h-3.5" /> },
    { id: "analytics", label: "Analytics", icon: <BarChart3 className="w-3.5 h-3.5" /> },
    { id: "ml", label: "ML Studio", icon: <Cpu className="w-3.5 h-3.5" /> },
    {
      id: "investigation",
      label: "Investigate",
      icon: <BrainCircuit className="w-3.5 h-3.5" />,
      accent: true,
    },
  ];

  return (
    <div className="flex h-screen bg-[#070709] text-[#F4F4F6] overflow-hidden font-sans antialiased">
      {/* Left Navigation Sidebar */}
      <Sidebar
        datasets={datasets}
        selectedDatasetId={selectedDatasetId}
        onSelectDataset={(id) => loadDatasetDetail(id)}
        onOpenUploadModal={() => {
          setDroppedFile(null);
          setIsUploadOpen(true);
        }}
        onDeleteDataset={handleDeleteDataset}
        onOpenCommandPalette={() => setCommandOpen(true)}
        onGoHome={() => {
          setSelectedDatasetId(null);
          setSelectedDatasetDetail(null);
          setActiveTab("overview");
        }}
        loading={loadingDatasets}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      {/* Main Content Workspace Area */}
      <div className="flex-1 flex flex-col h-screen overflow-hidden min-w-0">
        {/* Glass Top Header Bar */}
        <header className="h-16 px-4 sm:px-6 border-b border-white/[0.07] bg-[#0C0C0F]/90 backdrop-blur-md flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2.5 sm:gap-3 min-w-0">
            <div className="lg:hidden shrink-0">
              <BrandLogo
                showWordmark={!selectedDatasetDetail}
                onClick={() => {
                  setSelectedDatasetId(null);
                  setSelectedDatasetDetail(null);
                  setActiveTab("overview");
                }}
              />
            </div>

            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open dataset sidebar"
              className="lg:hidden p-2 rounded-lg cred-well text-[#A1A1AA] hover:text-white shrink-0"
            >
              <Menu className="w-4 h-4" />
            </button>

            {selectedDatasetDetail ? (
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="w-8 h-8 rounded-lg bg-sky-500/10 border border-sky-400/20 flex items-center justify-center shrink-0">
                  <FileSpreadsheet className="w-4 h-4 text-sky-400" />
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span
                      className="font-display font-bold text-sm text-[#F4F4F6] truncate"
                      title={selectedDatasetDetail.metadata.original_filename}
                    >
                      {selectedDatasetDetail.metadata.original_filename}
                    </span>
                    <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-white/[0.06] border border-white/[0.08] text-[#A1A1AA]">
                      {selectedDatasetDetail.metadata.file_format}
                    </span>
                  </div>
                  <div className="text-[11px] font-mono text-[#71717A] tabular-nums">
                    {selectedDatasetDetail.metadata.row_count.toLocaleString()} rows ·{" "}
                    {selectedDatasetDetail.metadata.column_count} cols
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex items-center gap-2.5">
                <span className="hidden sm:inline font-display font-bold text-sm text-[#F4F4F6]">
                  Workbench
                </span>
                <span className="hidden md:inline-block text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
                  Math, not vibes
                </span>
              </div>
            )}
          </div>

          {/* Right Header Navigation & Actions */}
          <div className="flex items-center gap-2.5 min-w-0">
            {selectedDatasetDetail ? (
              <SlidingTabs
                tabs={workspaceTabs}
                activeTab={activeTab}
                onChange={(t) => setActiveTab(t)}
              />
            ) : (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setCommandOpen(true)}
                  className="hidden sm:inline-flex items-center gap-2 px-3 py-1.5 text-xs font-mono text-[#A1A1AA] hover:text-white cred-well rounded-lg transition-colors tactile-btn"
                >
                  <Search className="w-3.5 h-3.5" />
                  <span>Quick Jump</span>
                  <kbd className="text-[10px] px-1 rounded bg-white/5 border border-white/10">
                    ⌘K
                  </kbd>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setDroppedFile(null);
                    setIsUploadOpen(true);
                  }}
                  className="flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff] transition-all tactile-btn"
                >
                  <UploadCloud className="w-4 h-4" />
                  <span>Upload Dataset</span>
                </button>
              </div>
            )}
          </div>
        </header>

        {/* Scrollable Viewport Body */}
        <main className="flex-1 overflow-y-auto p-4 sm:p-6">
          {error && (
            <div
              role="alert"
              className="mb-6 p-3.5 rounded-xl border border-rose-500/30 bg-rose-950/25 text-rose-300 text-xs flex items-center justify-between gap-2"
            >
              <span>{error}</span>
              <button
                type="button"
                onClick={() => setError(null)}
                className="text-[11px] font-mono text-rose-200 hover:underline"
              >
                Dismiss
              </button>
            </div>
          )}

          {loadingDetail ? (
            <div className="max-w-7xl mx-auto">
              <OverviewSkeleton />
            </div>
          ) : selectedDatasetDetail ? (
            <div className="max-w-7xl mx-auto animate-fade-up">
              {activeTab === "overview" && (
                <DatasetOverview
                  dataset={selectedDatasetDetail}
                  initialInspectColumn={inspectColumnName}
                  onClearInitialInspect={() => setInspectColumnName(null)}
                  onNavigateToExplorer={() => setActiveTab("explorer")}
                  onNavigateToAnalytics={(colName?: string) => {
                    if (colName) setAnalyticsFilterPrefill(colName);
                    setActiveTab("analytics");
                  }}
                  onNavigateToInvestigation={() => setActiveTab("investigation")}
                />
              )}
              {activeTab === "explorer" && (
                <DataExplorer
                  datasetId={selectedDatasetDetail.metadata.dataset_id}
                  datasetName={selectedDatasetDetail.metadata.original_filename}
                />
              )}
              {activeTab === "analytics" && (
                <AnalyticsWorkspace
                  dataset={selectedDatasetDetail}
                  prefillFilterColumn={analyticsFilterPrefill}
                  onClearPrefill={() => setAnalyticsFilterPrefill(null)}
                />
              )}
              {activeTab === "ml" && (
                <MLWorkspace dataset={selectedDatasetDetail} />
              )}
              {activeTab === "investigation" && (
                <InvestigationWorkspace dataset={selectedDatasetDetail} />
              )}
            </div>
          ) : (
            /* CRED × Swiggy Landing Dashboard */
            <div className="max-w-6xl mx-auto space-y-8 py-2 animate-fade-up">
              {/* Interactive Hero Banner with Dropzone */}
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setHeroDragging(true);
                }}
                onDragLeave={() => setHeroDragging(false)}
                onDrop={handleHeroDrop}
                className={`relative overflow-hidden p-8 sm:p-10 rounded-2xl cred-card transition-all duration-300 ${
                  heroDragging
                    ? "border-sky-400/60 ring-2 ring-sky-400/20 scale-[1.005]"
                    : ""
                }`}
              >
                <div className="absolute inset-0 pointer-events-auto opacity-65">
                  <Squares
                    speed={0.22}
                    squareSize={40}
                    direction="diagonal"
                    borderColor="rgba(255, 255, 255, 0.045)"
                    hoverFillColor="rgba(255, 255, 255, 0.05)"
                  />
                </div>
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_left,rgba(56,189,248,0.08),transparent_50%),radial-gradient(circle_at_center,transparent_30%,#0b0b0e_95%)]"
                />

                <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-8">
                  <div className="space-y-4 max-w-2xl">
                    <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full cred-well text-[11px] font-mono text-[#A1A1AA]">
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 inline-block animate-pulse motion-reduce:animate-none" />
                      <ShinyText text="DuckDB & SciPy warmed up" speed={4} />
                    </div>

                    <h1 className="font-display text-3xl sm:text-4xl font-extrabold tracking-tight text-[#F4F4F6] leading-[1.12]">
                      Ask tough questions.{" "}
                      <span className="text-transparent bg-clip-text bg-gradient-to-r from-white via-neutral-200 to-neutral-400">
                        Demand receipts.
                      </span>
                    </h1>

                    <p className="text-sm text-[#A1A1AA] leading-relaxed max-w-xl">
                      Slice tables with DuckDB, catch weird rows with ML, and run AI checks that cite every number.
                    </p>

                    <div className="pt-2 flex flex-wrap items-center gap-3">
                      <button
                        type="button"
                        onClick={() => {
                          setDroppedFile(null);
                          setIsUploadOpen(true);
                        }}
                        className="flex items-center gap-2 px-4 py-2.5 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff,0_10px_28px_-10px_rgba(255,255,255,0.4)] transition-all tactile-btn"
                      >
                        <UploadCloud className="w-4 h-4" />
                        <span>Upload CSV or XLSX</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setCommandOpen(true)}
                        className="flex items-center gap-2 px-4 py-2.5 text-xs font-medium rounded-lg cred-well text-[#D4D4D8] hover:text-white hover:border-white/15 transition-all tactile-btn"
                      >
                        <Search className="w-3.5 h-3.5" />
                        <span>Quick Jump (⌘K)</span>
                      </button>
                    </div>
                  </div>

                  {/* Embedded Drag-Drop Target Tile */}
                  <button
                    type="button"
                    onClick={() => {
                      setDroppedFile(null);
                      setIsUploadOpen(true);
                    }}
                    className="lg:w-72 shrink-0 rounded-xl border border-dashed border-white/15 hover:border-white/30 bg-[#0A0A0D]/80 backdrop-blur-md p-6 text-center space-y-2.5 transition-all tactile-btn group"
                  >
                    <div className="w-10 h-10 rounded-xl bg-white/[0.06] border border-white/10 flex items-center justify-center mx-auto text-[#D4D4D8] group-hover:scale-105 transition-transform">
                      <UploadCloud className="w-5 h-5 text-sky-400" />
                    </div>
                    <div className="text-xs font-semibold text-[#F4F4F6]">
                      {heroDragging ? "Let go, we've got it" : "Drop CSV or XLSX here"}
                    </div>
                    <div className="text-[11px] font-mono text-[#71717A]">
                      Instant profile · Max 50 MB
                    </div>
                  </button>
                </div>
              </div>

              {/* Core Engine Pillars */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <SpotlightCard spotlightColor="rgba(56, 189, 248, 0.08)">
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="w-8 h-8 rounded-lg bg-sky-500/10 border border-sky-400/20 flex items-center justify-center text-sky-400">
                        <BarChart3 className="w-4 h-4" />
                      </div>
                      <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                        DuckDB SQL
                      </span>
                    </div>
                    <div className="font-display text-sm font-bold text-[#F4F4F6]">
                      Fast SQL, Zero Drama
                    </div>
                    <p className="text-xs text-[#A1A1AA] leading-relaxed">
                      Group, rank, filter, and correlate at speed. Every metric keeps exact row counts.
                    </p>
                  </div>
                </SpotlightCard>

                <SpotlightCard spotlightColor="rgba(129, 140, 248, 0.09)">
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="w-8 h-8 rounded-lg bg-indigo-500/10 border border-indigo-400/20 flex items-center justify-center text-indigo-400">
                        <BrainCircuit className="w-4 h-4" />
                      </div>
                      <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                        Scikit-Learn
                      </span>
                    </div>
                    <div className="font-display text-sm font-bold text-[#F4F4F6]">
                      Spot the Weirdos
                    </div>
                    <p className="text-xs text-[#A1A1AA] leading-relaxed">
                      Catch outliers with Isolation Forest or cluster rows with K-Means and DBSCAN.
                    </p>
                  </div>
                </SpotlightCard>

                <SpotlightCard spotlightColor="rgba(16, 185, 129, 0.08)">
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-400/20 flex items-center justify-center text-emerald-400">
                        <ShieldCheck className="w-4 h-4" />
                      </div>
                      <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                        Verified DAG
                      </span>
                    </div>
                    <div className="font-display text-sm font-bold text-[#F4F4F6]">
                      AI That Shows Work
                    </div>
                    <p className="text-xs text-[#A1A1AA] leading-relaxed">
                      Ask in plain English. We build a query plan and verify every single claim.
                    </p>
                  </div>
                </SpotlightCard>
              </div>

              {/* Dataset Vault Cards */}
              <div className="space-y-3.5">
                <div className="flex items-center justify-between">
                  <h2 className="text-[11px] font-mono font-semibold uppercase tracking-[0.08em] text-[#A1A1AA]">
                    Dataset Vault ({datasets.length})
                  </h2>
                  <span className="text-[11px] font-mono text-[#71717A]">
                    Pick one to dive in
                  </span>
                </div>

                {datasets.length === 0 ? (
                  <div className="p-10 rounded-xl cred-card text-center space-y-3">
                    <Database className="w-8 h-8 mx-auto text-[#71717A]" />
                    <div className="font-display text-sm font-semibold text-[#F4F4F6]">
                      Your vault is empty
                    </div>
                    <p className="text-xs text-[#A1A1AA] max-w-sm mx-auto">
                      Toss in a CSV or Excel file. We&apos;ll map every column in seconds.
                    </p>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
                    {datasets.map((ds) => (
                      <SpotlightCard
                        key={ds.dataset_id}
                        interactive
                        onClick={() => loadDatasetDetail(ds.dataset_id)}
                        className="cursor-pointer group"
                        spotlightColor="rgba(255, 255, 255, 0.06)"
                      >
                        <div className="space-y-3.5">
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <div className="flex items-center gap-1.5">
                                <span
                                  className="font-display text-sm font-bold text-[#F4F4F6] truncate group-hover:text-white"
                                  title={ds.original_filename}
                                >
                                  {ds.original_filename}
                                </span>
                                <ArrowUpRight className="w-3.5 h-3.5 text-[#71717A] opacity-0 group-hover:opacity-100 transition-opacity shrink-0" />
                              </div>
                              <div className="text-[11px] font-mono text-[#71717A] mt-0.5">
                                Uploaded {new Date(ds.upload_timestamp).toLocaleDateString()}
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleDeleteDataset(ds.dataset_id);
                              }}
                              aria-label={`Delete ${ds.original_filename}`}
                              className="text-[#71717A] hover:text-rose-400 p-1 rounded opacity-0 group-hover:opacity-100 focus:opacity-100 transition-opacity"
                              title="Delete dataset"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>

                          <div className="grid grid-cols-3 gap-2 text-center text-xs font-mono">
                            <div className="p-2 rounded-lg cred-well">
                              <div className="text-[10px] text-[#71717A]">ROWS</div>
                              <div className="font-semibold text-[#F4F4F6] mt-0.5 tabular-nums">
                                {ds.row_count.toLocaleString()}
                              </div>
                            </div>
                            <div className="p-2 rounded-lg cred-well">
                              <div className="text-[10px] text-[#71717A]">COLS</div>
                              <div className="font-semibold text-[#F4F4F6] mt-0.5 tabular-nums">
                                {ds.column_count}
                              </div>
                            </div>
                            <div className="p-2 rounded-lg cred-well">
                              <div className="text-[10px] text-[#71717A]">FORMAT</div>
                              <div className="font-semibold text-sky-400 mt-0.5 uppercase">
                                {ds.file_format}
                              </div>
                            </div>
                          </div>
                        </div>
                      </SpotlightCard>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </main>
      </div>

      {/* Dataset Upload Modal */}
      <DatasetUploadModal
        isOpen={isUploadOpen}
        onClose={() => {
          setIsUploadOpen(false);
          setDroppedFile(null);
        }}
        onSuccess={handleUploadSuccess}
        initialFile={droppedFile}
      />

      {/* Global Command Palette */}
      <CommandPalette
        isOpen={commandOpen}
        onClose={() => setCommandOpen(false)}
        datasets={datasets}
        activeDatasetId={selectedDatasetId}
        activeColumns={selectedDatasetDetail?.profile.columns ?? []}
        onSelectDataset={(id) => loadDatasetDetail(id)}
        onSelectTab={(tab: CommandTab) => setActiveTab(tab)}
        onOpenUpload={() => {
          setDroppedFile(null);
          setIsUploadOpen(true);
        }}
        onInspectColumn={(colName) => setInspectColumnName(colName)}
      />
    </div>
  );
}
