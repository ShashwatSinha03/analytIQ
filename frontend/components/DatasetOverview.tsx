"use client";

import React, { useEffect, useMemo, useState } from "react";
import { DatasetDetailResponse, ColumnProfile, QualityWarning } from "@/types/api";
import {
  AlertCircle,
  AlertTriangle,
  Info,
  Hash,
  Type,
  Calendar,
  ToggleLeft,
  FileText,
  ArrowRight,
  Search,
  ChevronRight,
  SlidersHorizontal,
} from "lucide-react";
import { CountUp } from "@/components/reactbits/CountUp";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { InspectorDrawer } from "@/components/ui/InspectorDrawer";
import {
  HygieneRing,
  NumericWhiskerGlyph,
  CategoricalShareBar,
  ColumnCompositionBar,
} from "@/components/charts/SparkDistribution";
import { computeHygieneScore } from "@/lib/analytics-helpers";

interface DatasetOverviewProps {
  dataset: DatasetDetailResponse;
  initialInspectColumn?: string | null;
  onClearInitialInspect?: () => void;
  onNavigateToExplorer?: () => void;
  onNavigateToAnalytics?: (columnName?: string) => void;
  onNavigateToInvestigation?: () => void;
}

type TypeFilter = "all" | "numeric" | "categorical" | "datetime" | "boolean";

export function DatasetOverview({
  dataset,
  initialInspectColumn,
  onClearInitialInspect,
  onNavigateToExplorer,
  onNavigateToAnalytics,
  onNavigateToInvestigation,
}: DatasetOverviewProps) {
  const { metadata, profile } = dataset;
  const [columnSearch, setColumnSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<TypeFilter>("all");
  const [selectedColumn, setSelectedColumn] = useState<ColumnProfile | null>(null);

  useEffect(() => {
    if (initialInspectColumn) {
      const match = profile.columns.find((c) => c.name === initialInspectColumn);
      if (match) {
        setSelectedColumn(match);
      }
      onClearInitialInspect?.();
    }
  }, [initialInspectColumn, profile.columns, onClearInitialInspect]);

  const hygiene = useMemo(() => computeHygieneScore(profile), [profile]);

  const filteredColumns = useMemo(() => {
    return profile.columns.filter((col) => {
      const matchesName = col.name
        .toLowerCase()
        .includes(columnSearch.trim().toLowerCase());
      const matchesType =
        typeFilter === "all" ||
        col.inferred_type === typeFilter ||
        (typeFilter === "datetime" && col.candidate_datetime);
      return matchesName && matchesType;
    });
  }, [profile.columns, columnSearch, typeFilter]);

  const typeCounts = useMemo(() => {
    return {
      numeric: profile.columns.filter((c) => c.inferred_type === "numeric").length,
      categorical: profile.columns.filter((c) => c.inferred_type === "categorical").length,
      datetime: profile.columns.filter(
        (c) => c.inferred_type === "datetime" || c.candidate_datetime
      ).length,
      boolean: profile.columns.filter((c) => c.inferred_type === "boolean").length,
      text: profile.columns.filter((c) => c.inferred_type === "text").length,
    };
  }, [profile.columns]);

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case "numeric":
        return <Hash className="w-3.5 h-3.5 text-sky-400" />;
      case "categorical":
        return <Type className="w-3.5 h-3.5 text-emerald-400" />;
      case "datetime":
        return <Calendar className="w-3.5 h-3.5 text-amber-400" />;
      case "boolean":
        return <ToggleLeft className="w-3.5 h-3.5 text-purple-400" />;
      default:
        return <FileText className="w-3.5 h-3.5 text-[#A1A1AA]" />;
    }
  };

  const getWarningIcon = (severity: string) => {
    switch (severity) {
      case "error":
        return <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />;
      case "warning":
        return <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />;
      default:
        return <Info className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />;
    }
  };

  return (
    <div className="space-y-6">
      {/* Top KPI Bento Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        {/* Hygiene Score Card */}
        <SpotlightCard spotlightColor="rgba(16, 185, 129, 0.08)">
          <div className="flex items-center justify-between gap-3">
            <div>
              <div className="text-[10px] font-mono uppercase tracking-[0.08em] text-[#71717A]">
                Data Hygiene Score
              </div>
              <div className="flex items-baseline gap-1.5 mt-1">
                <span className="font-mono text-2xl font-bold text-[#F4F4F6] tabular-nums">
                  <CountUp to={hygiene.score} duration={0.9} />
                </span>
                <span className="text-xs font-mono text-[#71717A]">/100</span>
              </div>
              <div className="text-[11px] font-mono mt-1 text-[#A1A1AA]">
                {hygiene.avgCompletenessPct.toFixed(1)}% non-null · {hygiene.grade}
              </div>
            </div>
            <HygieneRing score={hygiene.score} size={50} />
          </div>
        </SpotlightCard>

        {/* Record Footprint */}
        <SpotlightCard spotlightColor="rgba(255, 255, 255, 0.06)">
          <div className="text-[10px] font-mono uppercase tracking-[0.08em] text-[#71717A]">
            Total Records
          </div>
          <div className="font-mono text-2xl font-bold text-[#F4F4F6] mt-1">
            <CountUp to={metadata.row_count} duration={1.0} />
          </div>
          <div className="text-[11px] font-mono mt-1">
            {profile.duplicate_rows_count > 0 ? (
              <span className="text-amber-400">
                <CountUp to={profile.duplicate_rows_count} duration={1.0} /> dupes (
                {profile.duplicate_rows_percentage.toFixed(1)}%)
              </span>
            ) : (
              <span className="text-emerald-400">0 duplicate rows</span>
            )}
          </div>
        </SpotlightCard>

        {/* Schema Architecture */}
        <SpotlightCard spotlightColor="rgba(56, 189, 248, 0.08)">
          <div className="flex items-baseline justify-between">
            <span className="text-[10px] font-mono uppercase tracking-[0.08em] text-[#71717A]">
              Schema Dimensions
            </span>
            <span className="font-mono text-lg font-bold text-[#F4F4F6]">
              <CountUp to={metadata.column_count} duration={0.8} />
            </span>
          </div>
          <div className="mt-2.5">
            <ColumnCompositionBar
              segments={[
                { label: "num", count: typeCounts.numeric, color: "#38BDF8" },
                { label: "cat", count: typeCounts.categorical, color: "#10B981" },
                { label: "date", count: typeCounts.datetime, color: "#F59E0B" },
                { label: "bool", count: typeCounts.boolean, color: "#A78BFA" },
                { label: "text", count: typeCounts.text, color: "#71717A" },
              ]}
            />
          </div>
        </SpotlightCard>

        {/* Source Provenance */}
        <SpotlightCard spotlightColor="rgba(255, 255, 255, 0.06)">
          <div className="text-[10px] font-mono uppercase tracking-[0.08em] text-[#71717A]">
            Source Archive
          </div>
          <div className="flex items-center gap-2 mt-1">
            <span className="font-mono text-xl font-bold text-[#F4F4F6] uppercase">
              {metadata.file_format}
            </span>
            <span className="text-xs font-mono px-2 py-0.5 rounded cred-well text-[#D4D4D8]">
              {formatBytes(metadata.file_size_bytes)}
            </span>
          </div>
          <div
            className="text-[11px] font-mono text-[#A1A1AA] mt-1.5 truncate"
            title={metadata.original_filename}
          >
            {new Date(metadata.upload_timestamp).toLocaleDateString(undefined, {
              month: "short",
              day: "numeric",
              hour: "2-digit",
              minute: "2-digit",
            })}
            {metadata.selected_sheet ? ` · ${metadata.selected_sheet}` : ""}
          </div>
        </SpotlightCard>
      </div>

      {/* Quick Action Command Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 rounded-xl cred-surface">
        <div className="text-xs text-[#A1A1AA] font-mono">
          Ready for inspection, DuckDB SQL, ML anomaly detection, or AI DAG investigation.
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {onNavigateToExplorer && (
            <button
              type="button"
              onClick={onNavigateToExplorer}
              className="px-3 py-1.5 text-xs font-medium rounded-lg cred-well hover:border-white/20 text-[#D4D4D8] hover:text-white transition-colors tactile-btn"
            >
              Inspect Raw Rows
            </button>
          )}
          {onNavigateToAnalytics && (
            <button
              type="button"
              onClick={() => onNavigateToAnalytics()}
              className="px-3 py-1.5 text-xs font-medium rounded-lg cred-well hover:border-white/20 text-[#D4D4D8] hover:text-white transition-colors tactile-btn"
            >
              Query Workbench
            </button>
          )}
          {onNavigateToInvestigation && (
            <button
              type="button"
              onClick={onNavigateToInvestigation}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff] transition-all tactile-btn"
            >
              <span>Ask Investigation Question</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Quality Diagnostics Section */}
      {profile.warnings && profile.warnings.length > 0 && (
        <div className="rounded-xl cred-surface p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-semibold text-[#F4F4F6]">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              <span className="font-display">
                Data Quality Diagnostics ({profile.warnings.length})
              </span>
            </div>
            <span className="text-[10px] font-mono text-[#71717A]">
              Click a column badge to open inspector
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs">
            {profile.warnings.map((warn: QualityWarning, idx: number) => {
              const linkedCol = warn.column
                ? profile.columns.find((c) => c.name === warn.column)
                : undefined;
              return (
                <div
                  key={idx}
                  className="flex items-start gap-2.5 p-3 rounded-lg cred-well"
                >
                  {getWarningIcon(warn.severity)}
                  <div className="space-y-1 min-w-0 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      {warn.column && (
                        <button
                          type="button"
                          onClick={() => linkedCol && setSelectedColumn(linkedCol)}
                          className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-white/5 hover:bg-white/10 border border-white/10 text-[#F4F4F6] transition-colors"
                        >
                          {warn.column}
                        </button>
                      )}
                      <span className="text-[10px] uppercase font-mono text-[#71717A]">
                        {warn.code}
                      </span>
                    </div>
                    <p className="text-[#D4D4D8] text-[11px] leading-relaxed">
                      {warn.message}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Visual Schema & Column Profiles Table */}
      <div className="rounded-xl cred-surface overflow-hidden">
        <div className="p-4 border-b border-white/[0.07] flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <h3 className="font-display text-sm font-bold text-[#F4F4F6]">
              Schema &amp; Inline Distribution Profiles
            </h3>
            <p className="text-xs text-[#A1A1AA] mt-0.5">
              Click any column row to open the quartile &amp; top-value Inspector Drawer.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Type Filter Pills */}
            <div className="inline-flex items-center gap-1 p-1 rounded-lg cred-well text-[11px] font-mono">
              {(["all", "numeric", "categorical", "datetime", "boolean"] as TypeFilter[]).map(
                (t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setTypeFilter(t)}
                    className={`px-2 py-1 rounded capitalize transition-colors ${
                      typeFilter === t
                        ? "bg-[#22222A] text-[#F4F4F6] border border-white/10"
                        : "text-[#71717A] hover:text-[#D4D4D8]"
                    }`}
                  >
                    {t}
                  </button>
                )
              )}
            </div>

            <div className="relative w-full sm:w-56">
              <Search className="w-3.5 h-3.5 text-[#71717A] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Filter columns..."
                value={columnSearch}
                onChange={(e) => setColumnSearch(e.target.value)}
                aria-label="Filter columns by name"
                className="w-full text-xs pl-8 pr-3 py-1.5 rounded-lg cred-well text-[#F4F4F6] placeholder-[#71717A] focus:outline-none"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-[#D4D4D8] border-collapse">
            <thead>
              <tr className="border-b border-white/[0.07] bg-[#0C0C0F] text-[#71717A] font-mono text-[10px] uppercase tracking-wider">
                <th className="py-2.5 px-4 font-medium">Column</th>
                <th className="py-2.5 px-4 font-medium">Type</th>
                <th className="py-2.5 px-4 font-medium">Missingness</th>
                <th className="py-2.5 px-4 font-medium">Cardinality</th>
                <th className="py-2.5 px-4 font-medium">Inline Distribution</th>
                <th className="py-2.5 px-4 font-medium text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.05] font-mono">
              {filteredColumns.map((col) => {
                const isSelected = selectedColumn?.name === col.name;
                const nullColor =
                  col.null_percentage === 0
                    ? "bg-emerald-400"
                    : col.null_percentage <= 15
                    ? "bg-amber-400"
                    : "bg-rose-400";

                return (
                  <tr
                    key={col.name}
                    onClick={() => setSelectedColumn(col)}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? "bg-white/[0.07]" : "hover:bg-white/[0.03]"
                    }`}
                  >
                    <td className="py-3 px-4 font-medium text-[#F4F4F6]">
                      <div className="flex items-center gap-2">
                        <span>{col.name}</span>
                        {col.candidate_identifier && (
                          <span className="text-[10px] px-1.5 py-0.2 rounded bg-white/5 border border-white/10 text-[#A1A1AA] font-normal">
                            id
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="py-3 px-4">
                      <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md cred-well text-[11px] font-sans">
                        {getTypeIcon(col.inferred_type)}
                        <span className="capitalize text-[#D4D4D8]">{col.inferred_type}</span>
                      </div>
                    </td>

                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2.5">
                        <div className="w-12 h-1.5 rounded-full bg-white/[0.07] overflow-hidden shrink-0">
                          <div
                            className={`h-full rounded-full ${nullColor}`}
                            style={{
                              width: `${Math.max(
                                col.null_percentage > 0 ? 6 : 0,
                                Math.min(100, col.null_percentage)
                              )}%`,
                            }}
                          />
                        </div>
                        <span
                          className={`tabular-nums text-[11px] ${
                            col.null_percentage > 15
                              ? "text-amber-400"
                              : "text-[#A1A1AA]"
                          }`}
                        >
                          {col.null_count.toLocaleString()} ({col.null_percentage.toFixed(1)}%)
                        </span>
                      </div>
                    </td>

                    <td className="py-3 px-4 text-[#D4D4D8] tabular-nums">
                      {col.unique_count.toLocaleString()}
                    </td>

                    <td className="py-3 px-4">
                      {col.inferred_type === "numeric" && col.numeric_summary ? (
                        <NumericWhiskerGlyph summary={col.numeric_summary} compact />
                      ) : col.categorical_summary?.top_values ? (
                        <CategoricalShareBar
                          topValues={col.categorical_summary.top_values}
                        />
                      ) : (
                        <span className="text-[11px] text-[#71717A]">—</span>
                      )}
                    </td>

                    <td className="py-3 px-4 text-right">
                      <span className="inline-flex items-center gap-1 text-[11px] font-sans text-[#A1A1AA] hover:text-white">
                        <span>Inspect</span>
                        <ChevronRight className="w-3.5 h-3.5" />
                      </span>
                    </td>
                  </tr>
                );
              })}

              {filteredColumns.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-xs text-[#A1A1AA] font-sans">
                    No columns matched &ldquo;{columnSearch}&rdquo;.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Swiggy-Style Slide-Over Column Inspector Drawer */}
      <InspectorDrawer
        isOpen={Boolean(selectedColumn)}
        onClose={() => setSelectedColumn(null)}
        title={selectedColumn?.name ?? ""}
        subtitle={
          selectedColumn
            ? `${selectedColumn.non_null_count.toLocaleString()} valid · ${selectedColumn.null_count.toLocaleString()} nulls · ${selectedColumn.unique_count.toLocaleString()} distinct`
            : undefined
        }
        badge={
          selectedColumn && (
            <span className="inline-flex items-center gap-1 text-[10px] font-mono uppercase px-2 py-0.5 rounded cred-well text-[#D4D4D8]">
              {getTypeIcon(selectedColumn.inferred_type)}
              {selectedColumn.inferred_type}
            </span>
          )
        }
      >
        {selectedColumn && (
          <div className="space-y-5">
            {/* Numeric Distribution Detail */}
            {selectedColumn.inferred_type === "numeric" &&
              selectedColumn.numeric_summary && (
                <div className="space-y-4">
                  <div className="cred-card rounded-xl p-4 space-y-2">
                    <div className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                      Quartile &amp; Whisker Spread
                    </div>
                    <NumericWhiskerGlyph
                      summary={selectedColumn.numeric_summary}
                      compact={false}
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="p-3 rounded-xl cred-well">
                      <div className="text-[#71717A] text-[10px] font-mono uppercase">
                        Mean ± Std Dev
                      </div>
                      <div className="font-mono text-[#F4F4F6] mt-1 tabular-nums">
                        {selectedColumn.numeric_summary.mean?.toFixed(3) ?? "N/A"} ±{" "}
                        {selectedColumn.numeric_summary.std?.toFixed(3) ?? "0"}
                      </div>
                    </div>
                    <div className="p-3 rounded-xl cred-well">
                      <div className="text-[#71717A] text-[10px] font-mono uppercase">
                        Median
                      </div>
                      <div className="font-mono text-[#F4F4F6] mt-1 tabular-nums">
                        {selectedColumn.numeric_summary.median?.toFixed(3) ?? "N/A"}
                      </div>
                    </div>
                    <div className="p-3 rounded-xl cred-well">
                      <div className="text-[#71717A] text-[10px] font-mono uppercase">
                        Interquartile (Q1–Q3)
                      </div>
                      <div className="font-mono text-[#F4F4F6] mt-1 tabular-nums">
                        {selectedColumn.numeric_summary.q25?.toFixed(2) ?? "—"} →{" "}
                        {selectedColumn.numeric_summary.q75?.toFixed(2) ?? "—"}
                      </div>
                    </div>
                    <div className="p-3 rounded-xl cred-well">
                      <div className="text-[#71717A] text-[10px] font-mono uppercase">
                        Observed Bounds
                      </div>
                      <div className="font-mono text-[#F4F4F6] mt-1 tabular-nums">
                        [{selectedColumn.numeric_summary.min?.toFixed(2) ?? "—"},{" "}
                        {selectedColumn.numeric_summary.max?.toFixed(2) ?? "—"}]
                      </div>
                    </div>
                  </div>
                </div>
              )}

            {/* Categorical Breakdown Bars */}
            {selectedColumn.categorical_summary?.top_values && (
              <div className="cred-card rounded-xl p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
                    Top Frequent Values
                  </span>
                  {selectedColumn.categorical_summary.is_high_cardinality && (
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/20">
                      High Cardinality
                    </span>
                  )}
                </div>

                <div className="space-y-2.5">
                  {selectedColumn.categorical_summary.top_values.map((v, i) => (
                    <div key={i} className="space-y-1 text-xs font-mono">
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className="text-[#F4F4F6] truncate"
                          title={v.value}
                        >
                          {v.value || "<empty>"}
                        </span>
                        <span className="text-[#A1A1AA] shrink-0 tabular-nums">
                          {v.count.toLocaleString()} ({v.percentage.toFixed(1)}%)
                        </span>
                      </div>
                      <div className="h-1.5 rounded-full cred-well overflow-hidden">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-emerald-500/80 to-sky-400"
                          style={{ width: `${Math.max(2, v.percentage)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Coverage Metadata */}
            <div className="cred-well rounded-xl p-4 space-y-2 text-xs font-mono">
              <div className="flex items-center justify-between">
                <span className="text-[#71717A]">Completeness</span>
                <span className="text-emerald-400 tabular-nums">
                  {(100 - selectedColumn.null_percentage).toFixed(2)}%
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[#71717A]">Duplicate Values</span>
                <span className="text-[#D4D4D8] tabular-nums">
                  {selectedColumn.duplicate_count.toLocaleString()}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[#71717A]">Candidate Datetime</span>
                <span className="text-[#D4D4D8]">
                  {selectedColumn.candidate_datetime ? "Yes" : "No"}
                </span>
              </div>
            </div>

            {onNavigateToAnalytics && (
              <button
                type="button"
                onClick={() => {
                  const colName = selectedColumn.name;
                  setSelectedColumn(null);
                  onNavigateToAnalytics(colName);
                }}
                className="w-full flex items-center justify-center gap-2 px-4 py-2.5 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff] transition-all tactile-btn"
              >
                <SlidersHorizontal className="w-3.5 h-3.5" />
                <span>Filter &amp; Analyze &ldquo;{selectedColumn.name}&rdquo;</span>
              </button>
            )}
          </div>
        )}
      </InspectorDrawer>
    </div>
  );
}
