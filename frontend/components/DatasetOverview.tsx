"use client";

import React, { useState } from "react";
import { DatasetDetailResponse, ColumnProfile, QualityWarning } from "@/types/api";
import { AlertCircle, AlertTriangle, Info, Hash, Type, Calendar, ToggleLeft, FileText, CheckCircle2 } from "lucide-react";
import { CountUp } from "@/components/reactbits/CountUp";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";

interface DatasetOverviewProps {
  dataset: DatasetDetailResponse;
  onNavigateToExplorer?: () => void;
  onNavigateToAnalytics?: () => void;
  onNavigateToInvestigation?: () => void;
}

export function DatasetOverview({
  dataset,
  onNavigateToExplorer,
  onNavigateToAnalytics,
  onNavigateToInvestigation,
}: DatasetOverviewProps) {
  const { metadata, profile } = dataset;
  const [columnSearch, setColumnSearch] = useState("");
  const [selectedColumn, setSelectedColumn] = useState<ColumnProfile | null>(null);

  const filteredColumns = profile.columns.filter((col) =>
    col.name.toLowerCase().includes(columnSearch.toLowerCase())
  );

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + " " + sizes[i];
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case "numeric":
        return <Hash className="w-3.5 h-3.5 text-blue-400" />;
      case "categorical":
        return <Type className="w-3.5 h-3.5 text-emerald-400" />;
      case "datetime":
        return <Calendar className="w-3.5 h-3.5 text-amber-400" />;
      case "boolean":
        return <ToggleLeft className="w-3.5 h-3.5 text-purple-400" />;
      default:
        return <FileText className="w-3.5 h-3.5 text-neutral-400" />;
    }
  };

  const getWarningIcon = (severity: string) => {
    switch (severity) {
      case "error":
        return <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />;
      case "warning":
        return <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />;
      default:
        return <Info className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />;
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Metadata Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <SpotlightCard
          className="p-4 rounded-lg border border-neutral-800 bg-[#19191b]"
          spotlightColor="rgba(255, 255, 255, 0.05)"
        >
          <div className="text-xs text-neutral-400">Total Rows</div>
          <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono">
            <CountUp to={metadata.row_count} duration={1.2} />
          </div>
          <div className="text-[11px] text-neutral-400 mt-1">
            {profile.duplicate_rows_count > 0 ? (
              <span className="text-amber-400">
                <CountUp to={profile.duplicate_rows_count} duration={1.2} /> dupes ({profile.duplicate_rows_percentage.toFixed(1)}%)
              </span>
            ) : (
              <span className="text-neutral-400">0 duplicate rows</span>
            )}
          </div>
        </SpotlightCard>

        <SpotlightCard
          className="p-4 rounded-lg border border-neutral-800 bg-[#19191b]"
          spotlightColor="rgba(255, 255, 255, 0.05)"
        >
          <div className="text-xs text-neutral-400">Columns</div>
          <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono">
            <CountUp to={metadata.column_count} duration={1.0} />
          </div>
          <div className="text-[11px] text-neutral-400 mt-1">
            <CountUp to={profile.columns.filter((c) => c.inferred_type === "numeric").length} duration={1.0} /> numeric,{" "}
            <CountUp to={profile.columns.filter((c) => c.inferred_type === "categorical").length} duration={1.0} /> cat
          </div>
        </SpotlightCard>

        <SpotlightCard
          className="p-4 rounded-lg border border-neutral-800 bg-[#19191b]"
          spotlightColor="rgba(255, 255, 255, 0.05)"
        >
          <div className="text-xs text-neutral-400">Format & Size</div>
          <div className="text-xl font-semibold text-neutral-100 mt-1 font-mono uppercase">
            {metadata.file_format}
          </div>
          <div className="text-[11px] text-neutral-400 mt-1">
            {formatBytes(metadata.file_size_bytes)}
            {metadata.selected_sheet && ` · Sheet: ${metadata.selected_sheet}`}
          </div>
        </SpotlightCard>

        <SpotlightCard
          className="p-4 rounded-lg border border-neutral-800 bg-[#19191b]"
          spotlightColor="rgba(255, 255, 255, 0.05)"
        >
          <div className="text-xs text-neutral-400">Uploaded</div>
          <div className="text-sm font-medium text-neutral-200 mt-1.5 truncate">
            {new Date(metadata.upload_timestamp).toLocaleDateString(undefined, {
              month: "short",
              day: "numeric",
              hour: "2-digit",
              minute: "2-digit",
            })}
          </div>
          <div className="text-[11px] text-neutral-400 mt-1 truncate" title={metadata.original_filename}>
            {metadata.original_filename}
          </div>
        </SpotlightCard>
      </div>

      {/* Quick Action Navigation Bar */}
      <div className="flex flex-wrap items-center gap-2 p-2.5 rounded-lg border border-neutral-800/80 bg-[#141415]">
        <span className="text-xs text-neutral-400 px-2">Dataset actions:</span>
        {onNavigateToExplorer && (
          <button
            onClick={onNavigateToExplorer}
            className="px-3 py-1.5 text-xs font-medium rounded bg-[#232325] hover:bg-neutral-700 text-neutral-200 transition-colors"
          >
            Explore Raw Data
          </button>
        )}
        {onNavigateToAnalytics && (
          <button
            onClick={onNavigateToAnalytics}
            className="px-3 py-1.5 text-xs font-medium rounded bg-[#232325] hover:bg-neutral-700 text-neutral-200 transition-colors"
          >
            Deterministic Analytics
          </button>
        )}
        {onNavigateToInvestigation && (
          <button
            onClick={onNavigateToInvestigation}
            className="px-3 py-1.5 text-xs font-medium rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors"
          >
            Ask Business Question
          </button>
        )}
      </div>

      {/* Quality Warnings Section */}
      {profile.warnings && profile.warnings.length > 0 && (
        <div className="rounded-lg border border-neutral-800 bg-[#19191b] p-4 space-y-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-neutral-300">
            <AlertTriangle className="w-4 h-4 text-amber-400" />
            <span>Dataset Quality Diagnostics ({profile.warnings.length})</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
            {profile.warnings.map((warn: QualityWarning, idx: number) => (
              <div
                key={idx}
                className="flex items-start gap-2.5 p-2.5 rounded border border-neutral-800/80 bg-[#141415]"
              >
                {getWarningIcon(warn.severity)}
                <div className="space-y-0.5">
                  <div className="flex items-center gap-1.5">
                    {warn.column && (
                      <span className="font-mono text-[11px] px-1.5 py-0.2 rounded bg-neutral-800 text-neutral-300">
                        {warn.column}
                      </span>
                    )}
                    <span className="text-[10px] uppercase font-mono text-neutral-400">{warn.code}</span>
                  </div>
                  <p className="text-neutral-300 text-[11px] leading-relaxed">{warn.message}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Column Schema & Profile Table */}
      <div className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden">
        <div className="p-4 border-b border-neutral-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-neutral-200">Schema & Column Profiles</h3>
            <p className="text-xs text-neutral-400 mt-0.5">
              Inferred data types, null counts, unique cardinalities, and distribution summaries.
            </p>
          </div>
          <div className="w-full sm:w-64">
            <input
              type="text"
              placeholder="Search column..."
              value={columnSearch}
              onChange={(e) => setColumnSearch(e.target.value)}
              className="w-full text-xs px-3 py-1.5 rounded border border-neutral-700/80 bg-[#141415] text-neutral-200 placeholder-neutral-500 focus:outline-none focus:border-neutral-500"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-neutral-300 border-collapse">
            <thead>
              <tr className="border-b border-neutral-800 bg-[#141415] text-neutral-400 font-mono text-[11px]">
                <th className="py-2.5 px-4 font-medium">Column</th>
                <th className="py-2.5 px-4 font-medium">Type</th>
                <th className="py-2.5 px-4 font-medium">Null Values</th>
                <th className="py-2.5 px-4 font-medium">Unique Count</th>
                <th className="py-2.5 px-4 font-medium">Distribution / Top Values</th>
                <th className="py-2.5 px-4 font-medium text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-800/60 font-mono">
              {filteredColumns.map((col) => {
                const isSelected = selectedColumn?.name === col.name;
                return (
                  <tr
                    key={col.name}
                    className={`hover:bg-[#202023] transition-colors ${
                      isSelected ? "bg-[#232326]" : ""
                    }`}
                  >
                    <td className="py-2.5 px-4 font-medium text-neutral-100 flex items-center gap-2">
                      <span>{col.name}</span>
                      {col.candidate_identifier && (
                        <span className="text-[10px] px-1 py-0.2 rounded bg-neutral-800 text-neutral-400 font-normal">
                          id
                        </span>
                      )}
                    </td>

                    <td className="py-2.5 px-4">
                      <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-[#141415] border border-neutral-800 text-[11px] font-sans">
                        {getTypeIcon(col.inferred_type)}
                        <span className="capitalize">{col.inferred_type}</span>
                      </div>
                    </td>

                    <td className="py-2.5 px-4">
                      {col.null_count > 0 ? (
                        <span className={col.null_percentage > 20 ? "text-amber-400" : "text-neutral-300"}>
                          {col.null_count.toLocaleString()} ({col.null_percentage.toFixed(1)}%)
                        </span>
                      ) : (
                        <span className="text-neutral-400">0 (0%)</span>
                      )}
                    </td>

                    <td className="py-2.5 px-4 text-neutral-300">
                      {col.unique_count.toLocaleString()}
                    </td>

                    <td className="py-2.5 px-4 font-sans text-neutral-300 max-w-xs truncate">
                      {col.inferred_type === "numeric" && col.numeric_summary ? (
                        <span className="text-[11px] text-neutral-400">
                          μ: {col.numeric_summary.mean?.toFixed(2) ?? "—"} · min:{" "}
                          {col.numeric_summary.min?.toFixed(2) ?? "—"} · max:{" "}
                          {col.numeric_summary.max?.toFixed(2) ?? "—"}
                        </span>
                      ) : col.categorical_summary?.top_values ? (
                        <span className="text-[11px] text-neutral-400 truncate">
                          {col.categorical_summary.top_values
                            .slice(0, 3)
                            .map((tv) => `${tv.value} (${tv.percentage.toFixed(0)}%)`)
                            .join(", ")}
                        </span>
                      ) : (
                        <span className="text-neutral-400">—</span>
                      )}
                    </td>

                    <td className="py-2.5 px-4 text-right">
                      <button
                        onClick={() => setSelectedColumn(isSelected ? null : col)}
                        className="text-[11px] font-sans px-2 py-1 rounded bg-[#141415] hover:bg-neutral-800 text-neutral-300 transition-colors"
                      >
                        {isSelected ? "Close" : "Inspect"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Column Detail Inspector Drawer / Box */}
        {selectedColumn && (
          <div className="p-4 border-t border-neutral-800 bg-[#141415] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-neutral-200">
                  Column Inspection: {selectedColumn.name}
                </span>
                <span className="text-xs px-2 py-0.5 rounded bg-neutral-800 text-neutral-400 font-mono">
                  {selectedColumn.inferred_type}
                </span>
              </div>
              <button
                onClick={() => setSelectedColumn(null)}
                className="text-xs text-neutral-400 hover:text-neutral-200"
              >
                ✕ Dismiss
              </button>
            </div>

            {selectedColumn.inferred_type === "numeric" && selectedColumn.numeric_summary && (
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-2.5 rounded bg-[#19191b] border border-neutral-800">
                  <div className="text-neutral-400 text-[11px]">Mean / Std Dev</div>
                  <div className="font-mono text-neutral-200 mt-1">
                    {selectedColumn.numeric_summary.mean?.toFixed(3) ?? "N/A"} ±{" "}
                    {selectedColumn.numeric_summary.std?.toFixed(3) ?? "0"}
                  </div>
                </div>
                <div className="p-2.5 rounded bg-[#19191b] border border-neutral-800">
                  <div className="text-neutral-400 text-[11px]">Median / Quartiles</div>
                  <div className="font-mono text-neutral-200 mt-1">
                    {selectedColumn.numeric_summary.median?.toFixed(3) ?? "N/A"} (Q1:{" "}
                    {selectedColumn.numeric_summary.q25?.toFixed(2) ?? "—"}, Q3:{" "}
                    {selectedColumn.numeric_summary.q75?.toFixed(2) ?? "—"})
                  </div>
                </div>
                <div className="p-2.5 rounded bg-[#19191b] border border-neutral-800">
                  <div className="text-neutral-400 text-[11px]">Min / Max Bounds</div>
                  <div className="font-mono text-neutral-200 mt-1">
                    [{selectedColumn.numeric_summary.min?.toFixed(2) ?? "—"},{" "}
                    {selectedColumn.numeric_summary.max?.toFixed(2) ?? "—"}]
                  </div>
                </div>
                <div className="p-2.5 rounded bg-[#19191b] border border-neutral-800">
                  <div className="text-neutral-400 text-[11px]">Validity Coverage</div>
                  <div className="font-mono text-neutral-200 mt-1">
                    {selectedColumn.non_null_count.toLocaleString()} valid (
                    {(100 - selectedColumn.null_percentage).toFixed(1)}%)
                  </div>
                </div>
              </div>
            )}

            {selectedColumn.categorical_summary?.top_values && (
              <div className="space-y-2">
                <div className="text-xs text-neutral-400">
                  Top Frequent Values (out of {selectedColumn.unique_count.toLocaleString()} distinct categories):
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  {selectedColumn.categorical_summary.top_values.map((v, i) => (
                    <div
                      key={i}
                      className="p-2 rounded bg-[#19191b] border border-neutral-800 flex items-center justify-between text-xs font-mono"
                    >
                      <span className="text-neutral-200 truncate pr-2" title={v.value}>
                        {v.value || "<empty>"}
                      </span>
                      <span className="text-neutral-400 shrink-0">
                        {v.count.toLocaleString()} ({v.percentage.toFixed(1)}%)
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
