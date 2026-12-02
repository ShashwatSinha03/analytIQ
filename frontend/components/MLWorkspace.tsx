"use client";

import React, { useEffect, useMemo, useState } from "react";
import { detectAnomalies, clusterDataset } from "@/lib/api";
import {
  DatasetDetailResponse,
  AnomalyDetectionRequest,
  AnomalyDetectionResponse,
  AnomalyRecord,
  ClusteringRequest,
  ClusteringResponse,
  ClusterAssignmentRecord,
} from "@/types/api";
import {
  AlertTriangle,
  Play,
  Sparkles,
  PieChart,
  ShieldAlert,
  Info,
  CheckCircle2,
} from "lucide-react";
import { SlidingTabs, TabOption } from "@/components/ui/SlidingTabs";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { ChartSkeleton } from "@/components/ui/Skeleton";
import { InspectorDrawer } from "@/components/ui/InspectorDrawer";
import { ScatterPlot2D, ScatterPoint } from "@/components/charts/ScatterPlot2D";

interface MLWorkspaceProps {
  dataset: DatasetDetailResponse;
}

export function MLWorkspace({ dataset }: MLWorkspaceProps) {
  const { metadata, profile } = dataset;
  const [activeTab, setActiveTab] = useState<"anomalies" | "clustering">("anomalies");

  const numericColumns = useMemo(
    () =>
      profile.columns
        .filter((c) => c.inferred_type === "numeric")
        .map((c) => c.name),
    [profile.columns]
  );

  const mlEligibleNumericColumns = useMemo(
    () =>
      profile.columns
        .filter((c) => c.inferred_type === "numeric" && !c.candidate_identifier)
        .map((c) => c.name),
    [profile.columns]
  );

  const defaultMlFeatures = useMemo(
    () =>
      (mlEligibleNumericColumns.length > 0
        ? mlEligibleNumericColumns
        : numericColumns
      ).slice(0, 4),
    [mlEligibleNumericColumns, numericColumns]
  );

  // Anomaly Detection State
  const [anomalyAlgo, setAnomalyAlgo] = useState<
    "isolation_forest" | "robust_zscore"
  >("isolation_forest");
  const [anomalyFeatures, setAnomalyFeatures] =
    useState<string[]>(defaultMlFeatures);
  const [contamination, setContamination] = useState<number>(0.05);
  const [anomalyScaling, setAnomalyScaling] = useState<
    "standard" | "robust" | "minmax" | "none"
  >("robust");
  const [anomalyMissing, setAnomalyMissing] = useState<
    "drop" | "median_impute" | "mean_impute"
  >("median_impute");
  const [anomalyLoading, setAnomalyLoading] = useState(false);
  const [anomalyError, setAnomalyError] = useState<string | null>(null);
  const [anomalyResult, setAnomalyResult] =
    useState<AnomalyDetectionResponse | null>(null);
  const [anomAxisX, setAnomAxisX] = useState<string>(defaultMlFeatures[0] || "");
  const [anomAxisY, setAnomAxisY] = useState<string>(
    defaultMlFeatures[1] || defaultMlFeatures[0] || ""
  );
  const [inspectedAnomaly, setInspectedAnomaly] = useState<AnomalyRecord | null>(
    null
  );

  // Clustering State
  const [clusterAlgo, setClusterAlgo] = useState<"kmeans" | "dbscan">("kmeans");
  const [clusterFeatures, setClusterFeatures] =
    useState<string[]>(defaultMlFeatures);
  const [kClusters, setKClusters] = useState<number>(3);
  const [eps, setEps] = useState<number>(0.5);
  const [minSamples, setMinSamples] = useState<number>(5);
  const [clusterScaling, setClusterScaling] = useState<
    "standard" | "robust" | "minmax" | "none"
  >("standard");
  const [clusterMissing, setClusterMissing] = useState<
    "drop" | "median_impute" | "mean_impute"
  >("median_impute");
  const [clusterLoading, setClusterLoading] = useState(false);
  const [clusterError, setClusterError] = useState<string | null>(null);
  const [clusterResult, setClusterResult] = useState<ClusteringResponse | null>(
    null
  );
  const [clusterAxisX, setClusterAxisX] = useState<string>(
    defaultMlFeatures[0] || ""
  );
  const [clusterAxisY, setClusterAxisY] = useState<string>(
    defaultMlFeatures[1] || defaultMlFeatures[0] || ""
  );
  const [inspectedAssignment, setInspectedAssignment] =
    useState<ClusterAssignmentRecord | null>(null);

  useEffect(() => {
    setAnomalyFeatures(defaultMlFeatures);
    setClusterFeatures(defaultMlFeatures);
    setAnomAxisX(defaultMlFeatures[0] || "");
    setAnomAxisY(defaultMlFeatures[1] || defaultMlFeatures[0] || "");
    setClusterAxisX(defaultMlFeatures[0] || "");
    setClusterAxisY(defaultMlFeatures[1] || defaultMlFeatures[0] || "");
    setAnomalyResult(null);
    setClusterResult(null);
    setAnomalyError(null);
    setClusterError(null);
    setInspectedAnomaly(null);
    setInspectedAssignment(null);
  }, [metadata.dataset_id, defaultMlFeatures]);

  const toggleFeature = (
    list: string[],
    setList: (val: string[]) => void,
    item: string
  ) => {
    if (list.includes(item)) {
      setList(list.filter((x) => x !== item));
    } else {
      setList([...list, item]);
    }
  };

  const handleRunAnomalies = async () => {
    setAnomalyLoading(true);
    setAnomalyError(null);
    setAnomalyResult(null);

    try {
      const chosen =
        anomalyFeatures.length > 0 ? anomalyFeatures : numericColumns;
      if (chosen[0]) setAnomAxisX(chosen[0]);
      if (chosen[1] ?? chosen[0]) setAnomAxisY(chosen[1] ?? chosen[0]);

      const req: AnomalyDetectionRequest = {
        algorithm: anomalyAlgo,
        features: anomalyFeatures.length > 0 ? anomalyFeatures : null,
        contamination,
        scaling: anomalyScaling,
        missing_value_strategy: anomalyMissing,
        limit: 100,
      };

      const res = await detectAnomalies(metadata.dataset_id, req);
      setAnomalyResult(res);
    } catch (err: unknown) {
      setAnomalyError(
        err instanceof Error ? err.message : "Failed to run anomaly detection."
      );
    } finally {
      setAnomalyLoading(false);
    }
  };

  const handleRunClustering = async () => {
    setClusterLoading(true);
    setClusterError(null);
    setClusterResult(null);

    try {
      const chosen =
        clusterFeatures.length > 0 ? clusterFeatures : numericColumns;
      if (chosen[0]) setClusterAxisX(chosen[0]);
      if (chosen[1] ?? chosen[0]) setClusterAxisY(chosen[1] ?? chosen[0]);

      const req: ClusteringRequest = {
        algorithm: clusterAlgo,
        features: clusterFeatures.length > 0 ? clusterFeatures : null,
        n_clusters: clusterAlgo === "kmeans" ? kClusters : undefined,
        eps: clusterAlgo === "dbscan" ? eps : undefined,
        min_samples: clusterAlgo === "dbscan" ? minSamples : undefined,
        scaling: clusterScaling,
        missing_value_strategy: clusterMissing,
        compute_evaluation: true,
        limit: 120,
      };

      const res = await clusterDataset(metadata.dataset_id, req);
      setClusterResult(res);
    } catch (err: unknown) {
      setClusterError(
        err instanceof Error ? err.message : "Failed to run clustering."
      );
    } finally {
      setClusterLoading(false);
    }
  };

  const mlTabs: TabOption<"anomalies" | "clustering">[] = [
    {
      id: "anomalies",
      label: "Anomaly Detection",
      icon: <ShieldAlert className="w-3.5 h-3.5 text-rose-400" />,
    },
    {
      id: "clustering",
      label: "Unsupervised Clustering",
      icon: <PieChart className="w-3.5 h-3.5 text-purple-400" />,
    },
  ];

  const anomalyScatterPoints = useMemo<ScatterPoint[]>(() => {
    if (!anomalyResult || !anomAxisX || !anomAxisY) return [];
    return anomalyResult.anomalies
      .map((a) => ({
        id: `anom-${a.row_index}`,
        x: Number(a.original_features[anomAxisX]),
        y: Number(a.original_features[anomAxisY]),
        label: `Row #${a.row_index}`,
        isHighlight: true,
        detailText: `Score: ${a.anomaly_score.toFixed(3)}`,
      }))
      .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y));
  }, [anomalyResult, anomAxisX, anomAxisY]);

  const clusterScatterPoints = useMemo<ScatterPoint[]>(() => {
    if (!clusterResult || !clusterAxisX || !clusterAxisY) return [];
    return clusterResult.sample_assignments
      .map((a) => ({
        id: `clust-${a.row_index}`,
        x: Number(a.original_features[clusterAxisX]),
        y: Number(a.original_features[clusterAxisY]),
        label: `Row #${a.row_index}`,
        groupId: a.cluster_id,
        isNoise: a.is_noise,
        detailText: a.is_noise ? "Noise" : `Cluster ${a.cluster_id}`,
      }))
      .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y));
  }, [clusterResult, clusterAxisX, clusterAxisY]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <SlidingTabs
          tabs={mlTabs}
          activeTab={activeTab}
          onChange={(t) => setActiveTab(t)}
          ariaLabel="Machine Learning mode"
        />
        <span className="text-[11px] font-mono text-[#71717A]">
          Scikit-learn pipeline · Click plotted points or rows for diagnostics
        </span>
      </div>

      {/* ANOMALY DETECTION TAB */}
      {activeTab === "anomalies" && (
        <div className="space-y-6">
          <div className="p-5 rounded-xl cred-card space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div>
                <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                  Detection Algorithm
                </label>
                <select
                  value={anomalyAlgo}
                  onChange={(e) =>
                    setAnomalyAlgo(
                      e.target.value as "isolation_forest" | "robust_zscore"
                    )
                  }
                  className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
                >
                  <option value="isolation_forest">
                    Isolation Forest (Multivariate)
                  </option>
                  <option value="robust_zscore">
                    Robust Z-Score (MAD Univariate)
                  </option>
                </select>
              </div>

              <div>
                <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                  <span>Contamination</span>
                  <span className="text-rose-400 font-semibold tabular-nums">
                    {(contamination * 100).toFixed(0)}%
                  </span>
                </div>
                <input
                  type="range"
                  min={0.01}
                  max={0.2}
                  step={0.01}
                  value={contamination}
                  onChange={(e) => setContamination(Number(e.target.value))}
                  aria-label="Contamination fraction"
                  className="w-full accent-rose-400 cursor-pointer mt-1.5"
                />
              </div>

              <div>
                <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                  Feature Scaling
                </label>
                <select
                  value={anomalyScaling}
                  onChange={(e) =>
                    setAnomalyScaling(
                      e.target.value as "standard" | "robust" | "minmax" | "none"
                    )
                  }
                  className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
                >
                  <option value="robust">Robust (Median/IQR)</option>
                  <option value="standard">Standard (Z-score)</option>
                  <option value="minmax">MinMax [0, 1]</option>
                  <option value="none">None</option>
                </select>
              </div>

              <div>
                <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                  Missing Values
                </label>
                <select
                  value={anomalyMissing}
                  onChange={(e) =>
                    setAnomalyMissing(
                      e.target.value as "drop" | "median_impute" | "mean_impute"
                    )
                  }
                  className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
                >
                  <option value="median_impute">Median Impute</option>
                  <option value="mean_impute">Mean Impute</option>
                  <option value="drop">Drop Incomplete Rows</option>
                </select>
              </div>
            </div>

            {/* Feature Pills */}
            <div className="space-y-2 pt-3 border-t border-white/[0.07]">
              <div className="text-[10px] font-mono uppercase tracking-wider text-[#71717A] flex items-center justify-between">
                <span>
                  Numeric Features ({anomalyFeatures.length} of{" "}
                  {numericColumns.length})
                </span>
                <button
                  type="button"
                  onClick={() => setAnomalyFeatures(numericColumns)}
                  className="text-sky-400 hover:underline lowercase"
                >
                  select all numeric
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto p-2 rounded-lg cred-well">
                {numericColumns.map((col) => {
                  const isChecked = anomalyFeatures.includes(col);
                  return (
                    <button
                      key={col}
                      type="button"
                      onClick={() =>
                        toggleFeature(anomalyFeatures, setAnomalyFeatures, col)
                      }
                      className={`text-[11px] font-mono px-2.5 py-1 rounded-md border transition-colors tactile-btn ${
                        isChecked
                          ? "bg-[#22222A] border-white/25 text-[#F4F4F6]"
                          : "bg-transparent border-white/[0.07] text-[#71717A] hover:text-[#D4D4D8]"
                      }`}
                    >
                      {col}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
              <span className="text-[11px] font-mono text-[#71717A]">
                Computes ranked outlier drivers and feature-level z-score attribution.
              </span>
              <button
                type="button"
                onClick={handleRunAnomalies}
                disabled={anomalyLoading || numericColumns.length === 0}
                className="inline-flex items-center justify-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff] transition-all tactile-btn disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>
                  {anomalyLoading ? "Scanning Anomalies..." : "Detect Anomalies"}
                </span>
              </button>
            </div>
          </div>

          {anomalyError && (
            <div
              role="alert"
              className="p-3.5 rounded-xl border border-rose-500/30 bg-rose-950/25 text-rose-300 text-xs flex items-center gap-2"
            >
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{anomalyError}</span>
            </div>
          )}

          {anomalyLoading && <ChartSkeleton />}

          {!anomalyLoading && anomalyResult && (
            <div className="space-y-4 animate-fade-up">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <SpotlightCard className="!p-4" spotlightColor="rgba(251,113,133,0.1)">
                  <div className="text-[#71717A] text-[10px] font-mono uppercase">
                    Detected Outliers
                  </div>
                  <div className="text-2xl font-bold text-rose-400 mt-1 font-mono tabular-nums">
                    {anomalyResult.anomalies_detected.toLocaleString()}
                  </div>
                  <div className="text-[11px] font-mono text-[#A1A1AA] mt-0.5">
                    {anomalyResult.anomaly_percentage.toFixed(2)}% of dataset
                  </div>
                </SpotlightCard>

                <SpotlightCard className="!p-4">
                  <div className="text-[#71717A] text-[10px] font-mono uppercase">
                    Processed Rows
                  </div>
                  <div className="text-2xl font-bold text-[#F4F4F6] mt-1 font-mono tabular-nums">
                    {anomalyResult.preprocessing_summary.processed_rows.toLocaleString()}
                  </div>
                  <div className="text-[11px] font-mono text-[#A1A1AA] mt-0.5">
                    {anomalyResult.preprocessing_summary.dropped_rows} dropped ·{" "}
                    {anomalyResult.preprocessing_summary.missing_value_handling}
                  </div>
                </SpotlightCard>

                <SpotlightCard className="!p-4">
                  <div className="text-[#71717A] text-[10px] font-mono uppercase">
                    Algorithm
                  </div>
                  <div className="text-sm font-bold text-[#F4F4F6] mt-2 font-mono capitalize">
                    {anomalyResult.algorithm.replace("_", " ")}
                  </div>
                  <div className="text-[11px] font-mono text-[#A1A1AA] mt-1">
                    {anomalyResult.preprocessing_summary.selected_features.length}{" "}
                    dims · {anomalyResult.preprocessing_summary.scaling_applied}
                  </div>
                </SpotlightCard>

                <SpotlightCard className="!p-4">
                  <div className="text-[#71717A] text-[10px] font-mono uppercase">
                    Execution Latency
                  </div>
                  <div className="text-2xl font-bold text-emerald-400 mt-1 font-mono tabular-nums">
                    {anomalyResult.execution_duration_ms.toFixed(1)} ms
                  </div>
                  <div className="text-[11px] font-mono text-[#A1A1AA] mt-0.5">
                    in-process scikit-learn
                  </div>
                </SpotlightCard>
              </div>

              {anomalyResult.warnings && anomalyResult.warnings.length > 0 && (
                <div className="p-3.5 rounded-xl border border-amber-500/30 bg-amber-950/20 text-amber-300 text-xs space-y-1">
                  <div className="flex items-center gap-1.5 font-semibold">
                    <AlertTriangle className="w-4 h-4" />
                    <span>Machine Learning Notice</span>
                  </div>
                  <ul className="list-disc list-inside text-[11px] space-y-0.5">
                    {anomalyResult.warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Interactive 2D Anomaly Scatter Plot */}
              {anomalyResult.anomalies.length > 0 &&
                anomalyResult.preprocessing_summary.selected_features.length >= 2 && (
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap items-center justify-end gap-2 text-[11px] font-mono">
                      <span className="text-[#71717A]">Plot axes:</span>
                      <select
                        value={anomAxisX}
                        onChange={(e) => setAnomAxisX(e.target.value)}
                        aria-label="X axis feature"
                        className="cred-well rounded-md px-2 py-1 text-[#F4F4F6]"
                      >
                        {anomalyResult.preprocessing_summary.selected_features.map(
                          (f) => (
                            <option key={f} value={f}>
                              X: {f}
                            </option>
                          )
                        )}
                      </select>
                      <select
                        value={anomAxisY}
                        onChange={(e) => setAnomAxisY(e.target.value)}
                        aria-label="Y axis feature"
                        className="cred-well rounded-md px-2 py-1 text-[#F4F4F6]"
                      >
                        {anomalyResult.preprocessing_summary.selected_features.map(
                          (f) => (
                            <option key={f} value={f}>
                              Y: {f}
                            </option>
                          )
                        )}
                      </select>
                    </div>

                    <ScatterPlot2D
                      points={anomalyScatterPoints}
                      xLabel={anomAxisX}
                      yLabel={anomAxisY}
                      title="Flagged Anomalies Feature Space"
                      subtitle="Click any rose point to inspect driver z-scores"
                      onSelectPoint={(pt) => {
                        const rowNum = Number(pt.id.replace("anom-", ""));
                        const rec = anomalyResult.anomalies.find(
                          (a) => a.row_index === rowNum
                        );
                        if (rec) setInspectedAnomaly(rec);
                      }}
                    />
                  </div>
                )}

              {/* Anomaly Table */}
              <div className="rounded-xl cred-surface overflow-hidden">
                <div className="p-3.5 border-b border-white/[0.07] text-xs font-semibold text-[#F4F4F6] flex items-center justify-between">
                  <span className="font-display">
                    Identified Outlier Records (Top {anomalyResult.anomalies.length})
                  </span>
                  <span className="text-[10px] font-mono text-[#71717A]">
                    Click row for full feature breakdown
                  </span>
                </div>
                <div className="overflow-x-auto max-h-96">
                  <table className="w-full text-left text-xs border-collapse font-mono">
                    <thead className="sticky top-0 bg-[#0C0C0F] border-b border-white/[0.07] text-[#71717A] text-[10px] uppercase">
                      <tr>
                        <th className="py-2.5 px-3.5">Row #</th>
                        <th className="py-2.5 px-3.5">Score</th>
                        <th className="py-2.5 px-3.5">Explanation</th>
                        <th className="py-2.5 px-3.5">Contributing Drivers</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.05] text-[#D4D4D8] text-[11px]">
                      {anomalyResult.anomalies.map((anom, idx) => (
                        <tr
                          key={idx}
                          onClick={() => setInspectedAnomaly(anom)}
                          className="hover:bg-white/[0.04] cursor-pointer transition-colors"
                        >
                          <td className="py-2.5 px-3.5 text-[#A1A1AA] font-bold tabular-nums">
                            {anom.row_index}
                          </td>
                          <td className="py-2.5 px-3.5 tabular-nums">
                            <span className="px-2 py-0.5 rounded bg-rose-500/15 border border-rose-500/30 text-rose-300 font-semibold">
                              {anom.anomaly_score.toFixed(3)}
                            </span>
                          </td>
                          <td className="py-2.5 px-3.5 font-sans text-[#D4D4D8] max-w-sm truncate">
                            {anom.explanation}
                          </td>
                          <td className="py-2.5 px-3.5">
                            <div className="flex flex-wrap gap-1">
                              {(anom.contributing_features ?? []).length === 0 ? (
                                <span className="px-1.5 py-0.5 rounded cred-well text-[#A1A1AA] text-[10px]">
                                  Multivariate interaction
                                </span>
                              ) : (
                                (anom.contributing_features ?? []).slice(0, 3).map((cf, cIdx) => {
                                  const zScore = cf.robust_z_score ?? cf.z_score;
                                  const zText =
                                    typeof zScore === "number" && Number.isFinite(zScore)
                                      ? `${zScore > 0 ? "+" : ""}${zScore.toFixed(1)}σ`
                                      : cf.deviation ?? "outlier";
                                  return (
                                    <span
                                      key={cIdx}
                                      className="px-1.5 py-0.5 rounded cred-well text-[#D4D4D8] text-[10px]"
                                    >
                                      {cf.feature}: {zText}
                                    </span>
                                  );
                                })
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* CLUSTERING TAB */}
      {activeTab === "clustering" && (
        <div className="space-y-6">
          <div className="p-5 rounded-xl cred-card space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div>
                <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                  Algorithm
                </label>
                <select
                  value={clusterAlgo}
                  onChange={(e) =>
                    setClusterAlgo(e.target.value as "kmeans" | "dbscan")
                  }
                  className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
                >
                  <option value="kmeans">K-Means (Partitioning)</option>
                  <option value="dbscan">DBSCAN (Density-Based)</option>
                </select>
              </div>

              {clusterAlgo === "kmeans" ? (
                <div>
                  <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                    <span>Clusters (k)</span>
                    <span className="text-sky-400 font-semibold tabular-nums">
                      k = {kClusters}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={2}
                    max={10}
                    step={1}
                    value={kClusters}
                    onChange={(e) => setKClusters(Number(e.target.value))}
                    aria-label="Number of clusters k"
                    className="w-full accent-sky-400 cursor-pointer mt-1.5"
                  />
                </div>
              ) : (
                <>
                  <div>
                    <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                      <span>Epsilon (eps)</span>
                      <span className="text-sky-400 font-semibold tabular-nums">
                        {eps.toFixed(1)}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0.1}
                      max={5.0}
                      step={0.1}
                      value={eps}
                      onChange={(e) => setEps(Number(e.target.value))}
                      aria-label="DBSCAN epsilon"
                      className="w-full accent-sky-400 cursor-pointer mt-1.5"
                    />
                  </div>
                  <div>
                    <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                      <span>Min Samples</span>
                      <span className="text-sky-400 font-semibold tabular-nums">
                        {minSamples}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={2}
                      max={30}
                      step={1}
                      value={minSamples}
                      onChange={(e) => setMinSamples(Number(e.target.value))}
                      aria-label="DBSCAN minimum samples"
                      className="w-full accent-sky-400 cursor-pointer mt-1.5"
                    />
                  </div>
                </>
              )}

              <div>
                <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                  Feature Scaling
                </label>
                <select
                  value={clusterScaling}
                  onChange={(e) =>
                    setClusterScaling(
                      e.target.value as "standard" | "robust" | "minmax" | "none"
                    )
                  }
                  className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
                >
                  <option value="standard">Standard (Z-score)</option>
                  <option value="robust">Robust (IQR)</option>
                  <option value="minmax">MinMax [0, 1]</option>
                  <option value="none">None</option>
                </select>
              </div>

              <div>
                <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                  Missing Values
                </label>
                <select
                  value={clusterMissing}
                  onChange={(e) =>
                    setClusterMissing(
                      e.target.value as "drop" | "median_impute" | "mean_impute"
                    )
                  }
                  className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
                >
                  <option value="median_impute">Median Impute</option>
                  <option value="mean_impute">Mean Impute</option>
                  <option value="drop">Drop Incomplete Rows</option>
                </select>
              </div>
            </div>

            <div className="space-y-2 pt-3 border-t border-white/[0.07]">
              <div className="text-[10px] font-mono uppercase tracking-wider text-[#71717A] flex items-center justify-between">
                <span>
                  Selected Dimensions ({clusterFeatures.length} of{" "}
                  {numericColumns.length})
                </span>
                <span>Minimum 2 dimensions required</span>
              </div>
              <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto p-2 rounded-lg cred-well">
                {numericColumns.map((col) => {
                  const isChecked = clusterFeatures.includes(col);
                  return (
                    <button
                      key={col}
                      type="button"
                      onClick={() =>
                        toggleFeature(clusterFeatures, setClusterFeatures, col)
                      }
                      className={`text-[11px] font-mono px-2.5 py-1 rounded-md border transition-colors tactile-btn ${
                        isChecked
                          ? "bg-[#22222A] border-white/25 text-[#F4F4F6]"
                          : "bg-transparent border-white/[0.07] text-[#71717A] hover:text-[#D4D4D8]"
                      }`}
                    >
                      {col}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
              <span className="text-[11px] font-mono text-[#71717A]">
                Computes Silhouette &amp; Davies-Bouldin separation metrics.
              </span>
              <button
                type="button"
                onClick={handleRunClustering}
                disabled={clusterLoading || clusterFeatures.length < 2}
                className="inline-flex items-center justify-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff] transition-all tactile-btn disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>{clusterLoading ? "Clustering..." : "Run Clustering"}</span>
              </button>
            </div>
          </div>

          {clusterError && (
            <div
              role="alert"
              className="p-3.5 rounded-xl border border-rose-500/30 bg-rose-950/25 text-rose-300 text-xs flex items-center gap-2"
            >
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{clusterError}</span>
            </div>
          )}

          {clusterLoading && <ChartSkeleton />}

          {!clusterLoading && clusterResult && (
            <div className="space-y-4 animate-fade-up">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <SpotlightCard className="!p-4">
                  <div className="text-[#71717A] text-[10px] font-mono uppercase">
                    Clusters Identified
                  </div>
                  <div className="text-2xl font-bold text-[#F4F4F6] mt-1 font-mono tabular-nums">
                    {clusterResult.cluster_count}
                  </div>
                  <div className="text-[11px] font-mono text-[#A1A1AA] mt-0.5">
                    {clusterResult.noise_count > 0 ? (
                      <span className="text-amber-400">
                        {clusterResult.noise_count} noise (
                        {clusterResult.noise_percentage.toFixed(1)}%)
                      </span>
                    ) : (
                      "0 noise points"
                    )}
                  </div>
                </SpotlightCard>

                <SpotlightCard className="!p-4">
                  <div className="text-[#71717A] text-[10px] font-mono uppercase">
                    Silhouette Score
                  </div>
                  <div
                    className={`text-2xl font-bold mt-1 font-mono tabular-nums ${
                      (clusterResult.evaluation?.silhouette_score ?? 0) >= 0.5
                        ? "text-emerald-400"
                        : (clusterResult.evaluation?.silhouette_score ?? 0) >= 0.3
                        ? "text-amber-400"
                        : "text-rose-400"
                    }`}
                  >
                    {clusterResult.evaluation?.metrics_available &&
                    clusterResult.evaluation.silhouette_score !== null &&
                    clusterResult.evaluation.silhouette_score !== undefined
                      ? clusterResult.evaluation.silhouette_score.toFixed(3)
                      : "N/A"}
                  </div>
                  <div className="text-[11px] font-mono text-[#A1A1AA] mt-0.5">
                    {clusterResult.evaluation?.metrics_available
                      ? "Range [-1.0, +1.0]"
                      : "Not computable"}
                  </div>
                </SpotlightCard>

                <SpotlightCard className="!p-4">
                  <div className="text-[#71717A] text-[10px] font-mono uppercase">
                    Davies-Bouldin Index
                  </div>
                  <div className="text-2xl font-bold text-sky-400 mt-1 font-mono tabular-nums">
                    {clusterResult.evaluation?.metrics_available &&
                    clusterResult.evaluation.davies_bouldin_index !== null &&
                    clusterResult.evaluation.davies_bouldin_index !== undefined
                      ? clusterResult.evaluation.davies_bouldin_index.toFixed(3)
                      : "N/A"}
                  </div>
                  <div className="text-[11px] font-mono text-[#A1A1AA] mt-0.5">
                    Lower = tighter separation
                  </div>
                </SpotlightCard>

                <SpotlightCard className="!p-4">
                  <div className="text-[#71717A] text-[10px] font-mono uppercase">
                    Latency
                  </div>
                  <div className="text-2xl font-bold text-[#F4F4F6] mt-1 font-mono tabular-nums">
                    {clusterResult.execution_duration_ms.toFixed(1)} ms
                  </div>
                  <div className="text-[11px] font-mono text-[#A1A1AA] mt-0.5 capitalize">
                    {clusterResult.algorithm}
                  </div>
                </SpotlightCard>
              </div>

              {clusterResult.evaluation &&
                !clusterResult.evaluation.metrics_available && (
                  <div className="p-3.5 rounded-xl cred-well text-[#A1A1AA] text-xs flex items-center gap-2">
                    <Info className="w-4 h-4 text-sky-400 shrink-0" />
                    <span>
                      Clustering evaluation metrics were not computable (fewer than 2 valid clusters or single-cluster solution).
                    </span>
                  </div>
                )}

              {/* 2D Cluster Scatter Plot */}
              {clusterResult.sample_assignments.length > 0 &&
                clusterResult.preprocessing_summary.selected_features.length >= 2 && (
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap items-center justify-end gap-2 text-[11px] font-mono">
                      <span className="text-[#71717A]">Plot axes:</span>
                      <select
                        value={clusterAxisX}
                        onChange={(e) => setClusterAxisX(e.target.value)}
                        aria-label="Cluster X axis"
                        className="cred-well rounded-md px-2 py-1 text-[#F4F4F6]"
                      >
                        {clusterResult.preprocessing_summary.selected_features.map(
                          (f) => (
                            <option key={f} value={f}>
                              X: {f}
                            </option>
                          )
                        )}
                      </select>
                      <select
                        value={clusterAxisY}
                        onChange={(e) => setClusterAxisY(e.target.value)}
                        aria-label="Cluster Y axis"
                        className="cred-well rounded-md px-2 py-1 text-[#F4F4F6]"
                      >
                        {clusterResult.preprocessing_summary.selected_features.map(
                          (f) => (
                            <option key={f} value={f}>
                              Y: {f}
                            </option>
                          )
                        )}
                      </select>
                    </div>

                    <ScatterPlot2D
                      points={clusterScatterPoints}
                      xLabel={clusterAxisX}
                      yLabel={clusterAxisY}
                      title="Sample Cluster Partitions (2D Projection)"
                      subtitle={`Showing ${clusterResult.sample_assignments.length} sampled observations · Click point to inspect`}
                      onSelectPoint={(pt) => {
                        const rowNum = Number(pt.id.replace("clust-", ""));
                        const rec = clusterResult.sample_assignments.find(
                          (a) => a.row_index === rowNum
                        );
                        if (rec) setInspectedAssignment(rec);
                      }}
                    />
                  </div>
                )}

              {/* Cluster Profiles */}
              <div className="space-y-3">
                <div className="font-display text-xs font-bold text-[#F4F4F6]">
                  Cluster Characteristics &amp; Centroid Profiles
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  {clusterResult.clusters.map((c) => (
                    <div
                      key={c.cluster_id}
                      className="p-4 rounded-xl cred-card space-y-3"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-display font-bold text-[#F4F4F6]">
                          {c.is_noise
                            ? "Noise / Outlier Partition"
                            : `Cluster ${c.cluster_id}`}
                        </span>
                        <span className="font-mono text-[#A1A1AA] tabular-nums">
                          {c.observation_count.toLocaleString()} rows (
                          {c.percentage.toFixed(1)}%)
                        </span>
                      </div>

                      <div className="h-1.5 rounded-full cred-well overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            c.is_noise ? "bg-[#71717A]" : "bg-sky-400"
                          }`}
                          style={{ width: `${Math.max(2, c.percentage)}%` }}
                        />
                      </div>

                      {c.distinguishing_features &&
                        c.distinguishing_features.length > 0 && (
                          <div className="text-[11px] font-mono text-[#A1A1AA]">
                            <span className="text-[#71717A]">Key drivers: </span>
                            <span className="text-emerald-400">
                              {c.distinguishing_features.join(", ")}
                            </span>
                          </div>
                        )}

                      <div className="pt-2 border-t border-white/[0.06] grid grid-cols-2 gap-1.5 text-[11px] font-mono">
                        {Object.entries(c.feature_means ?? {}).map(([feat, meanVal]) => (
                          <div
                            key={feat}
                            className="p-1.5 rounded cred-well truncate flex items-center justify-between gap-2"
                          >
                            <span className="text-[#71717A] truncate">{feat}</span>
                            <span className="text-[#F4F4F6] tabular-nums">
                              {typeof meanVal === "number" && Number.isFinite(meanVal)
                                ? meanVal.toFixed(2)
                                : "—"}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Anomaly Inspector Drawer */}
      <InspectorDrawer
        isOpen={Boolean(inspectedAnomaly)}
        onClose={() => setInspectedAnomaly(null)}
        title={`Outlier Row #${inspectedAnomaly?.row_index ?? ""}`}
        subtitle={`Anomaly score: ${inspectedAnomaly?.anomaly_score.toFixed(4) ?? ""}`}
        badge={
          <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-rose-500/15 border border-rose-500/30 text-rose-300">
            Outlier
          </span>
        }
      >
        {inspectedAnomaly && (
          <div className="space-y-4">
            <div className="p-3.5 rounded-xl cred-card text-xs text-[#D4D4D8] leading-relaxed">
              {inspectedAnomaly.explanation}
            </div>

            <div className="space-y-2">
              <div className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                Feature Deviation Z-Scores
              </div>
              {(inspectedAnomaly.contributing_features ?? []).length === 0 ? (
                <div className="p-3 rounded-xl cred-well text-[11px] font-mono text-[#A1A1AA]">
                  Isolated via multivariate feature interactions (no individual feature exceeded |z| ≥ 2.0σ).
                </div>
              ) : (
                (inspectedAnomaly.contributing_features ?? []).map((cf, i) => {
                  const zScore = cf.robust_z_score ?? cf.z_score;
                  const validZ = typeof zScore === "number" && Number.isFinite(zScore);
                  return (
                    <div
                      key={i}
                      className="p-3 rounded-xl cred-well flex items-center justify-between text-xs font-mono"
                    >
                      <div>
                        <div className="text-[#F4F4F6]">{cf.feature}</div>
                        <div className="text-[10px] text-[#71717A]">
                          Value: {String(cf.value)}
                        </div>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded font-semibold tabular-nums ${
                          validZ && Math.abs(zScore) >= 3
                            ? "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                            : "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                        }`}
                      >
                        {validZ
                          ? `${zScore > 0 ? "+" : ""}${zScore.toFixed(2)}σ`
                          : cf.deviation ?? "Flagged"}
                      </span>
                    </div>
                  );
                })
              )}
            </div>

            <div className="space-y-2">
              <div className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                Original Observation Values
              </div>
              <div className="grid grid-cols-2 gap-2">
                {Object.entries(inspectedAnomaly.original_features).map(([k, v]) => (
                  <div key={k} className="p-2.5 rounded-lg cred-well text-[11px] font-mono">
                    <div className="text-[#71717A] truncate">{k}</div>
                    <div className="text-[#F4F4F6] truncate mt-0.5">{String(v)}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </InspectorDrawer>

      {/* Cluster Assignment Inspector Drawer */}
      <InspectorDrawer
        isOpen={Boolean(inspectedAssignment)}
        onClose={() => setInspectedAssignment(null)}
        title={`Observation Row #${inspectedAssignment?.row_index ?? ""}`}
        subtitle={
          inspectedAssignment?.is_noise
            ? "DBSCAN Noise Point"
            : `Assigned to Cluster ${inspectedAssignment?.cluster_id ?? ""}`
        }
      >
        {inspectedAssignment && (
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(inspectedAssignment.original_features).map(([k, v]) => (
              <div key={k} className="p-2.5 rounded-lg cred-well text-[11px] font-mono">
                <div className="text-[#71717A] truncate">{k}</div>
                <div className="text-[#F4F4F6] truncate mt-0.5">{String(v)}</div>
              </div>
            ))}
          </div>
        )}
      </InspectorDrawer>
    </div>
  );
}
