"use client";

import React, { useState } from "react";
import { detectAnomalies, clusterDataset } from "@/lib/api";
import {
  DatasetDetailResponse,
  AnomalyDetectionRequest,
  AnomalyDetectionResponse,
  ClusteringRequest,
  ClusteringResponse,
} from "@/types/api";
import {
  AlertTriangle,
  Play,
  Clock,
  Sparkles,
  PieChart,
  ShieldAlert,
  Info,
  CheckCircle2,
} from "lucide-react";

interface MLWorkspaceProps {
  dataset: DatasetDetailResponse;
}

export function MLWorkspace({ dataset }: MLWorkspaceProps) {
  const { metadata, profile } = dataset;
  const [activeTab, setActiveTab] = useState<"anomalies" | "clustering">("anomalies");

  const numericColumns = profile.columns.filter((c) => c.inferred_type === "numeric").map((c) => c.name);
  const allColumns = profile.columns.map((c) => c.name);

  // Anomaly Detection State
  const [anomalyAlgo, setAnomalyAlgo] = useState<"isolation_forest" | "robust_zscore">("isolation_forest");
  const [anomalyFeatures, setAnomalyFeatures] = useState<string[]>(numericColumns.slice(0, 4));
  const [contamination, setContamination] = useState<number>(0.05);
  const [anomalyScaling, setAnomalyScaling] = useState<"standard" | "robust" | "minmax" | "none">("robust");
  const [anomalyMissing, setAnomalyMissing] = useState<"drop" | "median_impute" | "zero_impute">("median_impute");
  const [anomalyLoading, setAnomalyLoading] = useState(false);
  const [anomalyError, setAnomalyError] = useState<string | null>(null);
  const [anomalyResult, setAnomalyResult] = useState<AnomalyDetectionResponse | null>(null);

  // Clustering State
  const [clusterAlgo, setClusterAlgo] = useState<"kmeans" | "dbscan">("kmeans");
  const [clusterFeatures, setClusterFeatures] = useState<string[]>(numericColumns.slice(0, 4));
  const [kClusters, setKClusters] = useState<number>(3);
  const [eps, setEps] = useState<number>(0.5);
  const [minSamples, setMinSamples] = useState<number>(5);
  const [clusterScaling, setClusterScaling] = useState<"standard" | "robust" | "minmax" | "none">("standard");
  const [clusterMissing, setClusterMissing] = useState<"drop" | "median_impute" | "zero_impute">("median_impute");
  const [clusterLoading, setClusterLoading] = useState(false);
  const [clusterError, setClusterError] = useState<string | null>(null);
  const [clusterResult, setClusterResult] = useState<ClusteringResponse | null>(null);

  const toggleFeature = (list: string[], setList: (val: string[]) => void, item: string) => {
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
      const req: AnomalyDetectionRequest = {
        algorithm: anomalyAlgo,
        features: anomalyFeatures.length > 0 ? anomalyFeatures : null,
        contamination: contamination,
        scaling: anomalyScaling,
        missing_value_strategy: anomalyMissing,
        limit: 100,
      };

      const res = await detectAnomalies(metadata.dataset_id, req);
      setAnomalyResult(res);
    } catch (err: unknown) {
      setAnomalyError(err instanceof Error ? err.message : "Failed to run anomaly detection.");
    } finally {
      setAnomalyLoading(false);
    }
  };

  const handleRunClustering = async () => {
    setClusterLoading(true);
    setClusterError(null);
    setClusterResult(null);

    try {
      const req: ClusteringRequest = {
        algorithm: clusterAlgo,
        features: clusterFeatures.length > 0 ? clusterFeatures : null,
        k: clusterAlgo === "kmeans" ? kClusters : undefined,
        eps: clusterAlgo === "dbscan" ? eps : undefined,
        min_samples: clusterAlgo === "dbscan" ? minSamples : undefined,
        scaling: clusterScaling,
        missing_value_strategy: clusterMissing,
        compute_evaluation: true,
        limit: 100,
      };

      const res = await clusterDataset(metadata.dataset_id, req);
      setClusterResult(res);
    } catch (err: unknown) {
      setClusterError(err instanceof Error ? err.message : "Failed to run clustering.");
    } finally {
      setClusterLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Tab Switcher */}
      <div className="flex border-b border-neutral-800 gap-1 text-xs font-medium">
        <button
          onClick={() => setActiveTab("anomalies")}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-t transition-colors ${
            activeTab === "anomalies"
              ? "bg-[#19191b] border-t border-l border-r border-neutral-800 text-neutral-100"
              : "text-neutral-400 hover:text-neutral-200"
          }`}
        >
          <ShieldAlert className="w-3.5 h-3.5 text-rose-400" />
          <span>Anomaly Detection</span>
        </button>

        <button
          onClick={() => setActiveTab("clustering")}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-t transition-colors ${
            activeTab === "clustering"
              ? "bg-[#19191b] border-t border-l border-r border-neutral-800 text-neutral-100"
              : "text-neutral-400 hover:text-neutral-200"
          }`}
        >
          <PieChart className="w-3.5 h-3.5 text-blue-400" />
          <span>Clustering &amp; Segmentation</span>
        </button>
      </div>

      {/* ANOMALY DETECTION TAB */}
      {activeTab === "anomalies" && (
        <div className="space-y-6">
          {/* Controls Box */}
          <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
              <div>
                <label className="block text-[11px] font-mono text-neutral-400 mb-1">Algorithm</label>
                <select
                  value={anomalyAlgo}
                  onChange={(e) => setAnomalyAlgo(e.target.value as "isolation_forest" | "robust_zscore")}
                  className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                >
                  <option value="isolation_forest">Isolation Forest (Multivariate)</option>
                  <option value="robust_zscore">Robust MAD Z-score (Univariate)</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-mono text-neutral-400 mb-1">Contamination Rate</label>
                <select
                  value={contamination}
                  onChange={(e) => setContamination(Number(e.target.value))}
                  className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                >
                  <option value={0.01}>1% (Conservative)</option>
                  <option value={0.03}>3%</option>
                  <option value={0.05}>5% (Standard)</option>
                  <option value={0.1}>10% (Permissive)</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-mono text-neutral-400 mb-1">Feature Scaling</label>
                <select
                  value={anomalyScaling}
                  onChange={(e) => setAnomalyScaling(e.target.value as "standard" | "robust" | "minmax" | "none")}
                  className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                >
                  <option value="robust">Robust (Median / IQR)</option>
                  <option value="standard">Standard (Z-score)</option>
                  <option value="minmax">MinMax [0, 1]</option>
                  <option value="none">None (Raw)</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-mono text-neutral-400 mb-1">Missing Values</label>
                <select
                  value={anomalyMissing}
                  onChange={(e) => setAnomalyMissing(e.target.value as "drop" | "median_impute" | "zero_impute")}
                  className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                >
                  <option value="median_impute">Median Impute</option>
                  <option value="drop">Drop Incomplete Rows</option>
                  <option value="zero_impute">Zero Impute</option>
                </select>
              </div>
            </div>

            {/* Feature Selection Checklist */}
            <div className="space-y-1.5 pt-2 border-t border-neutral-800/80">
              <div className="text-[11px] font-mono text-neutral-400 flex items-center justify-between">
                <span>Selected Features ({anomalyFeatures.length} of {numericColumns.length}):</span>
                <span className="text-[10px] text-neutral-400">Select numeric dimensions for outlier detection</span>
              </div>
              <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto p-1 rounded bg-[#141415] border border-neutral-800/80">
                {numericColumns.map((col) => {
                  const isChecked = anomalyFeatures.includes(col);
                  return (
                    <button
                      key={col}
                      onClick={() => toggleFeature(anomalyFeatures, setAnomalyFeatures, col)}
                      className={`text-xs px-2 py-1 rounded border transition-colors ${
                        isChecked
                          ? "bg-neutral-800 border-neutral-600 text-neutral-100"
                          : "bg-transparent border-neutral-800/80 text-neutral-400 hover:text-neutral-300"
                      }`}
                    >
                      {col}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Run Button */}
            <div className="flex items-center justify-between pt-2">
              <span className="text-[11px] text-neutral-400">
                Deterministic ML engine running scikit-learn &amp; SciPy.
              </span>
              <button
                onClick={handleRunAnomalies}
                disabled={anomalyLoading || anomalyFeatures.length === 0}
                className="flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>{anomalyLoading ? "Detecting Outliers..." : "Detect Anomalies"}</span>
              </button>
            </div>
          </div>

          {/* Anomaly Error */}
          {anomalyError && (
            <div className="p-3 rounded-lg border border-rose-900/50 bg-rose-950/20 text-rose-300 text-xs flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{anomalyError}</span>
            </div>
          )}

          {/* Anomaly Results Display */}
          {anomalyResult && (
            <div className="space-y-4">
              {/* Summary KPIs */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
                  <div className="text-neutral-400 text-[11px]">Detected Anomalies</div>
                  <div className="text-xl font-semibold text-rose-400 mt-1 font-mono">
                    {anomalyResult.anomalies_detected.toLocaleString()}
                  </div>
                  <div className="text-[11px] text-neutral-400 mt-0.5">
                    {anomalyResult.anomaly_percentage.toFixed(2)}% of dataset
                  </div>
                </div>

                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
                  <div className="text-neutral-400 text-[11px]">Analyzed Rows</div>
                  <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono">
                    {anomalyResult.total_rows_analyzed.toLocaleString()}
                  </div>
                  <div className="text-[11px] text-neutral-400 mt-0.5">
                    {anomalyResult.preprocessing_summary.dropped_rows} dropped
                  </div>
                </div>

                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
                  <div className="text-neutral-400 text-[11px]">Algorithm Used</div>
                  <div className="text-sm font-semibold text-neutral-200 mt-1.5 font-mono capitalize">
                    {anomalyResult.algorithm.replace("_", " ")}
                  </div>
                  <div className="text-[11px] text-neutral-400 mt-0.5">
                    {anomalyResult.preprocessing_summary.selected_features.length} features evaluated
                  </div>
                </div>

                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
                  <div className="text-neutral-400 text-[11px]">Execution Time</div>
                  <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono">
                    {anomalyResult.execution_duration_ms.toFixed(1)} ms
                  </div>
                  <div className="text-[11px] text-neutral-400 mt-0.5">in-process scikit-learn</div>
                </div>
              </div>

              {/* Warnings Banner */}
              {anomalyResult.warnings && anomalyResult.warnings.length > 0 && (
                <div className="p-3 rounded-lg border border-amber-900/50 bg-amber-950/20 text-amber-300 text-xs space-y-1">
                  <div className="flex items-center gap-1.5 font-semibold">
                    <AlertTriangle className="w-4 h-4" />
                    <span>Machine Learning Notice:</span>
                  </div>
                  <ul className="list-disc list-inside text-[11px] space-y-0.5">
                    {anomalyResult.warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Anomaly Records Table */}
              <div className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden">
                <div className="p-3 border-b border-neutral-800 text-xs font-semibold text-neutral-200">
                  Identified Outlier Records (Showing top {anomalyResult.anomalies.length})
                </div>
                <div className="overflow-x-auto max-h-96">
                  <table className="w-full text-left text-xs border-collapse font-mono">
                    <thead className="sticky top-0 bg-[#141415] border-b border-neutral-800 text-neutral-400 text-[11px]">
                      <tr>
                        <th className="py-2.5 px-3">Row #</th>
                        <th className="py-2.5 px-3">Score</th>
                        <th className="py-2.5 px-3">Explanation</th>
                        <th className="py-2.5 px-3">Contributing Drivers (z-score)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-800/60 text-neutral-300 text-[11px]">
                      {anomalyResult.anomalies.map((anom, idx) => (
                        <tr key={idx} className="hover:bg-[#202023] transition-colors">
                          <td className="py-2 px-3 text-neutral-400 font-bold">{anom.row_index}</td>
                          <td className="py-2 px-3">
                            <span className="px-1.5 py-0.5 rounded bg-rose-950/60 border border-rose-800 text-rose-300 font-semibold">
                              {anom.anomaly_score.toFixed(3)}
                            </span>
                          </td>
                          <td className="py-2 px-3 font-sans text-neutral-300 max-w-sm truncate">
                            {anom.explanation}
                          </td>
                          <td className="py-2 px-3">
                            <div className="flex flex-wrap gap-1">
                              {anom.contributing_features.slice(0, 3).map((cf, cIdx) => (
                                <span
                                  key={cIdx}
                                  className="px-1.5 py-0.2 rounded bg-[#141415] border border-neutral-800 text-neutral-300 text-[10px]"
                                >
                                  {cf.feature}: {cf.z_score > 0 ? `+${cf.z_score.toFixed(1)}σ` : `${cf.z_score.toFixed(1)}σ`}
                                </span>
                              ))}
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
          {/* Controls Box */}
          <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
              <div>
                <label className="block text-[11px] font-mono text-neutral-400 mb-1">Algorithm</label>
                <select
                  value={clusterAlgo}
                  onChange={(e) => setClusterAlgo(e.target.value as "kmeans" | "dbscan")}
                  className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                >
                  <option value="kmeans">K-Means (Partitioning)</option>
                  <option value="dbscan">DBSCAN (Density-Based)</option>
                </select>
              </div>

              {clusterAlgo === "kmeans" ? (
                <div>
                  <label className="block text-[11px] font-mono text-neutral-400 mb-1">Clusters (k)</label>
                  <input
                    type="number"
                    min={2}
                    max={12}
                    value={kClusters}
                    onChange={(e) => setKClusters(Number(e.target.value))}
                    className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                  />
                </div>
              ) : (
                <>
                  <div>
                    <label className="block text-[11px] font-mono text-neutral-400 mb-1">Epsilon (eps)</label>
                    <input
                      type="number"
                      step={0.1}
                      min={0.1}
                      max={10}
                      value={eps}
                      onChange={(e) => setEps(Number(e.target.value))}
                      className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-mono text-neutral-400 mb-1">Min Samples</label>
                    <input
                      type="number"
                      min={2}
                      max={50}
                      value={minSamples}
                      onChange={(e) => setMinSamples(Number(e.target.value))}
                      className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                    />
                  </div>
                </>
              )}

              <div>
                <label className="block text-[11px] font-mono text-neutral-400 mb-1">Feature Scaling</label>
                <select
                  value={clusterScaling}
                  onChange={(e) => setClusterScaling(e.target.value as "standard" | "robust" | "minmax" | "none")}
                  className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                >
                  <option value="standard">Standard (Z-score)</option>
                  <option value="robust">Robust (IQR)</option>
                  <option value="minmax">MinMax [0, 1]</option>
                  <option value="none">None</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-mono text-neutral-400 mb-1">Missing Value Strategy</label>
                <select
                  value={clusterMissing}
                  onChange={(e) => setClusterMissing(e.target.value as "drop" | "median_impute" | "zero_impute")}
                  className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                >
                  <option value="median_impute">Median Impute</option>
                  <option value="drop">Drop Incomplete Rows</option>
                  <option value="zero_impute">Zero Impute</option>
                </select>
              </div>
            </div>

            {/* Feature Selection */}
            <div className="space-y-1.5 pt-2 border-t border-neutral-800/80">
              <div className="text-[11px] font-mono text-neutral-400 flex items-center justify-between">
                <span>Selected Dimensions ({clusterFeatures.length} of {numericColumns.length}):</span>
                <span className="text-[10px] text-neutral-400">At least 2 features required for clustering</span>
              </div>
              <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto p-1 rounded bg-[#141415] border border-neutral-800/80">
                {numericColumns.map((col) => {
                  const isChecked = clusterFeatures.includes(col);
                  return (
                    <button
                      key={col}
                      onClick={() => toggleFeature(clusterFeatures, setClusterFeatures, col)}
                      className={`text-xs px-2 py-1 rounded border transition-colors ${
                        isChecked
                          ? "bg-neutral-800 border-neutral-600 text-neutral-100"
                          : "bg-transparent border-neutral-800/80 text-neutral-400 hover:text-neutral-300"
                      }`}
                    >
                      {col}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Run Button */}
            <div className="flex items-center justify-between pt-2">
              <span className="text-[11px] text-neutral-400">
                Evaluation calculates Silhouette &amp; Davies-Bouldin metrics.
              </span>
              <button
                onClick={handleRunClustering}
                disabled={clusterLoading || clusterFeatures.length < 2}
                className="flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>{clusterLoading ? "Clustering..." : "Run Clustering"}</span>
              </button>
            </div>
          </div>

          {/* Clustering Error */}
          {clusterError && (
            <div className="p-3 rounded-lg border border-rose-900/50 bg-rose-950/20 text-rose-300 text-xs flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{clusterError}</span>
            </div>
          )}

          {/* Clustering Results */}
          {clusterResult && (
            <div className="space-y-4">
              {/* KPIs & Evaluation Metrics */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
                  <div className="text-neutral-400 text-[11px]">Clusters Identified</div>
                  <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono">
                    {clusterResult.cluster_count}
                  </div>
                  <div className="text-[11px] text-neutral-400 mt-0.5">
                    {clusterResult.noise_count > 0 ? (
                      <span className="text-amber-400">
                        {clusterResult.noise_count} noise ({clusterResult.noise_percentage.toFixed(1)}%)
                      </span>
                    ) : (
                      "0 noise points"
                    )}
                  </div>
                </div>

                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
                  <div className="text-neutral-400 text-[11px]">Silhouette Score</div>
                  <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono">
                    {clusterResult.evaluation?.metrics_available &&
                    clusterResult.evaluation.silhouette_score !== null &&
                    clusterResult.evaluation.silhouette_score !== undefined
                      ? clusterResult.evaluation.silhouette_score.toFixed(3)
                      : "N/A"}
                  </div>
                  <div className="text-[11px] text-neutral-400 mt-0.5">
                    {clusterResult.evaluation?.metrics_available ? "Separation [-1, 1]" : "Not computable"}
                  </div>
                </div>

                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
                  <div className="text-neutral-400 text-[11px]">Davies-Bouldin Index</div>
                  <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono">
                    {clusterResult.evaluation?.metrics_available &&
                    clusterResult.evaluation.davies_bouldin_index !== null &&
                    clusterResult.evaluation.davies_bouldin_index !== undefined
                      ? clusterResult.evaluation.davies_bouldin_index.toFixed(3)
                      : "N/A"}
                  </div>
                  <div className="text-[11px] text-neutral-400 mt-0.5">Lower indicates tighter clusters</div>
                </div>

                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
                  <div className="text-neutral-400 text-[11px]">Duration</div>
                  <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono">
                    {clusterResult.execution_duration_ms.toFixed(1)} ms
                  </div>
                  <div className="text-[11px] text-neutral-400 mt-0.5 font-mono capitalize">
                    {clusterResult.algorithm}
                  </div>
                </div>
              </div>

              {/* Evaluation Metrics Not Available Explicit Notice */}
              {clusterResult.evaluation && !clusterResult.evaluation.metrics_available && (
                <div className="p-3 rounded-lg border border-neutral-800 bg-[#19191b] text-neutral-400 text-xs flex items-center gap-2">
                  <Info className="w-4 h-4 text-neutral-400 shrink-0" />
                  <span>
                    Clustering evaluation metrics were not computable (e.g. fewer than 2 valid clusters or single-cluster solution).
                  </span>
                </div>
              )}

              {/* Cluster Profiles List */}
              <div className="space-y-3">
                <div className="text-xs font-semibold text-neutral-200">
                  Cluster Characteristics &amp; Centroid Profiles
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {clusterResult.clusters.map((c) => (
                    <div
                      key={c.cluster_id}
                      className="p-3 rounded-lg border border-neutral-800 bg-[#19191b] space-y-2"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-neutral-100">
                          {c.is_noise ? "Noise / Outlier Group" : `Cluster ${c.cluster_id}`}
                        </span>
                        <span className="font-mono text-neutral-400">
                          {c.observation_count.toLocaleString()} rows ({c.percentage.toFixed(1)}%)
                        </span>
                      </div>

                      {/* Distinguishing Features */}
                      {c.distinguishing_features && c.distinguishing_features.length > 0 && (
                        <div className="text-[11px] text-neutral-400">
                          <span className="text-neutral-500">Key features: </span>
                          <span className="text-neutral-300 font-mono">
                            {c.distinguishing_features.join(", ")}
                          </span>
                        </div>
                      )}

                      {/* Feature Means */}
                      <div className="pt-2 border-t border-neutral-800/80 grid grid-cols-2 gap-1 text-[11px] font-mono">
                        {Object.entries(c.feature_means).map(([feat, meanVal]) => (
                          <div key={feat} className="truncate">
                            <span className="text-neutral-500">{feat}: </span>
                            <span className="text-neutral-300">{meanVal.toFixed(2)}</span>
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
    </div>
  );
}
