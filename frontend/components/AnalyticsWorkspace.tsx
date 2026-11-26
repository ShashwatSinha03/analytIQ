"use client";

import React, { useState } from "react";
import { executeAnalytics } from "@/lib/api";
import {
  DatasetDetailResponse,
  AnalyticsRequest,
  AnalyticsResponse,
  FilterClause,
  FilterOperator,
  AggregationClause,
  AggregationFunction,
  TimeInterval,
} from "@/types/api";
import {
  Play,
  AlertTriangle,
  Clock,
  Layers,
  Calendar,
  Sparkles,
  BarChart2,
  TrendingUp,
  Info,
} from "lucide-react";

interface AnalyticsWorkspaceProps {
  dataset: DatasetDetailResponse;
}

type AnalysisMode = "aggregation" | "timeseries" | "correlation" | "comparison" | "ranking";

export function AnalyticsWorkspace({ dataset }: AnalyticsWorkspaceProps) {
  const { metadata, profile } = dataset;
  const [mode, setMode] = useState<AnalysisMode>("aggregation");

  // Common options
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyticsResponse | null>(null);

  // Column lists
  const allColumns = profile.columns.map((c) => c.name);
  const numericColumns = profile.columns.filter((c) => c.inferred_type === "numeric").map((c) => c.name);
  const categoricalColumns = profile.columns.filter((c) => c.inferred_type === "categorical").map((c) => c.name);
  const datetimeColumns = profile.columns.filter((c) => c.inferred_type === "datetime" || c.candidate_datetime).map((c) => c.name);

  // Mode 1: Aggregation & Grouping
  const [aggFunction, setAggFunction] = useState<AggregationFunction>("average");
  const [aggColumn, setAggColumn] = useState<string>(numericColumns[0] || allColumns[0] || "");
  const [groupByColumn, setGroupByColumn] = useState<string>(categoricalColumns[0] || "");

  // Mode 2: Time Series
  const [timeColumn, setTimeColumn] = useState<string>(datetimeColumns[0] || allColumns[0] || "");
  const [timeInterval, setTimeInterval] = useState<TimeInterval>("monthly");
  const [timeAggFunc, setTimeAggFunc] = useState<AggregationFunction>("sum");
  const [timeMetricColumn, setTimeMetricColumn] = useState<string>(numericColumns[0] || allColumns[0] || "");

  // Mode 3: Correlation
  const [corrX, setCorrX] = useState<string>(numericColumns[0] || "");
  const [corrY, setCorrY] = useState<string>(numericColumns[1] || numericColumns[0] || "");
  const [corrMethod, setCorrMethod] = useState<"pearson" | "spearman">("pearson");

  // Mode 4: Group Comparison
  const [compMetric, setCompMetric] = useState<string>(numericColumns[0] || "");
  const [compGroup, setCompGroup] = useState<string>(categoricalColumns[0] || "");

  // Mode 5: Ranking
  const [rankOrderBy, setRankOrderBy] = useState<string>(numericColumns[0] || allColumns[0] || "");
  const [rankDirection, setRankDirection] = useState<"desc" | "asc">("desc");
  const [rankTopN, setRankTopN] = useState<number>(10);

  // Filters
  const [filters, setFilters] = useState<FilterClause[]>([]);

  const addFilter = () => {
    setFilters([
      ...filters,
      { column: allColumns[0] || "", operator: "equals", value: "" },
    ]);
  };

  const removeFilter = (idx: number) => {
    setFilters(filters.filter((_, i) => i !== idx));
  };

  const updateFilter = (idx: number, patch: Partial<FilterClause>) => {
    setFilters(filters.map((f, i) => (i === idx ? { ...f, ...patch } : f)));
  };

  const handleExecute = async () => {
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      let req: AnalyticsRequest = {};

      // Clean filters: omit empty values for operators that require values
      const activeFilters = filters
        .filter((f) => {
          if (f.operator === "is_null" || f.operator === "is_not_null") return true;
          return f.value !== undefined && f.value !== "" && f.value !== null;
        })
        .map((f) => {
          // Coerce numeric if column is numeric
          const isNum = numericColumns.includes(f.column);
          let val = f.value;
          if (isNum && typeof val === "string" && !isNaN(Number(val))) {
            val = Number(val);
          }
          return { ...f, value: val };
        });

      if (activeFilters.length > 0) {
        req.filters = activeFilters;
      }

      if (mode === "aggregation") {
        req.aggregations = [
          {
            function: aggFunction,
            column: aggFunction === "count" ? null : aggColumn,
            alias: `${aggFunction}_${aggColumn || "rows"}`,
          },
        ];
        if (groupByColumn) {
          req.group_by = [groupByColumn];
          req.sort_by = [{ column: `${aggFunction}_${aggColumn || "rows"}`, direction: "desc" }];
        }
        req.limit = 50;
      } else if (mode === "timeseries") {
        req.time_dimension = {
          column: timeColumn,
          interval: timeInterval,
          alias: `${timeColumn}_${timeInterval}`,
        };
        req.aggregations = [
          {
            function: timeAggFunc,
            column: timeAggFunc === "count" ? null : timeMetricColumn,
            alias: `${timeAggFunc}_${timeMetricColumn}`,
          },
        ];
        req.limit = 100;
      } else if (mode === "correlation") {
        req.correlation = {
          x_column: corrX,
          y_column: corrY,
          method: corrMethod,
        };
      } else if (mode === "comparison") {
        req.comparison = {
          metric_column: compMetric,
          group_column: compGroup,
        };
      } else if (mode === "ranking") {
        req.group_ranking = {
          order_by: rankOrderBy,
          direction: rankDirection,
          top_n: rankTopN,
          include_rank_in_output: true,
        };
      }

      const res = await executeAnalytics(metadata.dataset_id, req);
      setResult(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to execute analytics query.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Mode Selection Tabs */}
      <div className="flex border-b border-neutral-800 gap-1 overflow-x-auto pb-1 text-xs font-medium">
        <button
          onClick={() => setMode("aggregation")}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-t transition-colors ${
            mode === "aggregation"
              ? "bg-[#19191b] border-t border-l border-r border-neutral-800 text-neutral-100"
              : "text-neutral-400 hover:text-neutral-200"
          }`}
        >
          <Layers className="w-3.5 h-3.5 text-blue-400" />
          <span>Aggregation &amp; Grouping</span>
        </button>

        <button
          onClick={() => setMode("timeseries")}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-t transition-colors ${
            mode === "timeseries"
              ? "bg-[#19191b] border-t border-l border-r border-neutral-800 text-neutral-100"
              : "text-neutral-400 hover:text-neutral-200"
          }`}
        >
          <Calendar className="w-3.5 h-3.5 text-amber-400" />
          <span>Time Series</span>
        </button>

        <button
          onClick={() => setMode("correlation")}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-t transition-colors ${
            mode === "correlation"
              ? "bg-[#19191b] border-t border-l border-r border-neutral-800 text-neutral-100"
              : "text-neutral-400 hover:text-neutral-200"
          }`}
        >
          <TrendingUp className="w-3.5 h-3.5 text-emerald-400" />
          <span>Correlation</span>
        </button>

        <button
          onClick={() => setMode("comparison")}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-t transition-colors ${
            mode === "comparison"
              ? "bg-[#19191b] border-t border-l border-r border-neutral-800 text-neutral-100"
              : "text-neutral-400 hover:text-neutral-200"
          }`}
        >
          <BarChart2 className="w-3.5 h-3.5 text-purple-400" />
          <span>Group Comparison</span>
        </button>

        <button
          onClick={() => setMode("ranking")}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-t transition-colors ${
            mode === "ranking"
              ? "bg-[#19191b] border-t border-l border-r border-neutral-800 text-neutral-100"
              : "text-neutral-400 hover:text-neutral-200"
          }`}
        >
          <Sparkles className="w-3.5 h-3.5 text-cyan-400" />
          <span>Top Ranking</span>
        </button>
      </div>

      {/* Query Formulation Form */}
      <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-4">
        {mode === "aggregation" && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Aggregation</label>
              <select
                value={aggFunction}
                onChange={(e) => setAggFunction(e.target.value as AggregationFunction)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                <option value="average">average (mean)</option>
                <option value="sum">sum</option>
                <option value="median">median</option>
                <option value="count">count (rows)</option>
                <option value="count_distinct">count distinct</option>
                <option value="minimum">minimum</option>
                <option value="maximum">maximum</option>
                <option value="standard_deviation">std deviation</option>
              </select>
            </div>

            {aggFunction !== "count" && (
              <div>
                <label className="block text-[11px] font-mono text-neutral-400 mb-1">Target Column</label>
                <select
                  value={aggColumn}
                  onChange={(e) => setAggColumn(e.target.value)}
                  className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
                >
                  {numericColumns.map((c) => (
                    <option key={c} value={c}>
                      {c} (numeric)
                    </option>
                  ))}
                  {allColumns
                    .filter((c) => !numericColumns.includes(c))
                    .map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                </select>
              </div>
            )}

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Group By (Dimension)</label>
              <select
                value={groupByColumn}
                onChange={(e) => setGroupByColumn(e.target.value)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                <option value="">(None - overall aggregate)</option>
                {categoricalColumns.map((c) => (
                  <option key={c} value={c}>
                    {c} (categorical)
                  </option>
                ))}
                {allColumns
                  .filter((c) => !categoricalColumns.includes(c))
                  .map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
              </select>
            </div>
          </div>
        )}

        {mode === "timeseries" && (
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Date / Timestamp</label>
              <select
                value={timeColumn}
                onChange={(e) => setTimeColumn(e.target.value)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                {datetimeColumns.map((c) => (
                  <option key={c} value={c}>
                    {c} (datetime)
                  </option>
                ))}
                {allColumns
                  .filter((c) => !datetimeColumns.includes(c))
                  .map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Interval Cadence</label>
              <select
                value={timeInterval}
                onChange={(e) => setTimeInterval(e.target.value as TimeInterval)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                <option value="daily">daily</option>
                <option value="weekly">weekly</option>
                <option value="monthly">monthly</option>
                <option value="quarterly">quarterly</option>
                <option value="yearly">yearly</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Aggregation Function</label>
              <select
                value={timeAggFunc}
                onChange={(e) => setTimeAggFunc(e.target.value as AggregationFunction)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                <option value="sum">sum</option>
                <option value="average">average</option>
                <option value="count">count</option>
                <option value="median">median</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Metric Column</label>
              <select
                value={timeMetricColumn}
                onChange={(e) => setTimeMetricColumn(e.target.value)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}

        {mode === "correlation" && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">X Column (Numeric)</label>
              <select
                value={corrX}
                onChange={(e) => setCorrX(e.target.value)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Y Column (Numeric)</label>
              <select
                value={corrY}
                onChange={(e) => setCorrY(e.target.value)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Method</label>
              <select
                value={corrMethod}
                onChange={(e) => setCorrMethod(e.target.value as "pearson" | "spearman")}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                <option value="pearson">Pearson (Linear)</option>
                <option value="spearman">Spearman (Rank Monotonic)</option>
              </select>
            </div>
          </div>
        )}

        {mode === "comparison" && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Metric Column (Numeric)</label>
              <select
                value={compMetric}
                onChange={(e) => setCompMetric(e.target.value)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Group By Column (Categorical)</label>
              <select
                value={compGroup}
                onChange={(e) => setCompGroup(e.target.value)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                {categoricalColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
                {allColumns
                  .filter((c) => !categoricalColumns.includes(c))
                  .map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
              </select>
            </div>
          </div>
        )}

        {mode === "ranking" && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Order By Metric</label>
              <select
                value={rankOrderBy}
                onChange={(e) => setRankOrderBy(e.target.value)}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
                {allColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Direction</label>
              <select
                value={rankDirection}
                onChange={(e) => setRankDirection(e.target.value as "desc" | "asc")}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              >
                <option value="desc">Highest First (Descending)</option>
                <option value="asc">Lowest First (Ascending)</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono text-neutral-400 mb-1">Top N Records</label>
              <input
                type="number"
                min={1}
                max={500}
                value={rankTopN}
                onChange={(e) => setRankTopN(Number(e.target.value))}
                className="w-full text-xs bg-[#141415] border border-neutral-700/80 rounded px-2.5 py-1.5 text-neutral-200 focus:outline-none"
              />
            </div>
          </div>
        )}

        {/* Optional Row Filters */}
        <div className="pt-2 border-t border-neutral-800/80 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-mono text-neutral-400">Row Filters (Optional)</span>
            <button
              onClick={addFilter}
              className="text-[11px] text-neutral-300 hover:text-white px-2 py-0.5 rounded bg-[#141415] border border-neutral-700/80"
            >
              + Add Filter
            </button>
          </div>

          {filters.map((flt, idx) => (
            <div key={idx} className="flex items-center gap-2">
              <select
                value={flt.column}
                onChange={(e) => updateFilter(idx, { column: e.target.value })}
                className="text-xs bg-[#141415] border border-neutral-700/80 rounded px-2 py-1 text-neutral-200"
              >
                {allColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>

              <select
                value={flt.operator}
                onChange={(e) => updateFilter(idx, { operator: e.target.value as FilterOperator })}
                className="text-xs bg-[#141415] border border-neutral-700/80 rounded px-2 py-1 text-neutral-200"
              >
                <option value="equals">=</option>
                <option value="not_equals">≠</option>
                <option value="greater_than">&gt;</option>
                <option value="greater_than_or_equal">≥</option>
                <option value="less_than">&lt;</option>
                <option value="less_than_or_equal">≤</option>
                <option value="contains">contains</option>
                <option value="is_null">is null</option>
                <option value="is_not_null">is not null</option>
              </select>

              {flt.operator !== "is_null" && flt.operator !== "is_not_null" && (
                <input
                  type="text"
                  placeholder="Filter value..."
                  value={String(flt.value ?? "")}
                  onChange={(e) => updateFilter(idx, { value: e.target.value })}
                  className="flex-1 text-xs bg-[#141415] border border-neutral-700/80 rounded px-2 py-1 text-neutral-200"
                />
              )}

              <button
                onClick={() => removeFilter(idx)}
                className="text-xs text-neutral-400 hover:text-rose-400 px-1.5 py-1"
              >
                ✕
              </button>
            </div>
          ))}
        </div>

        {/* Submit Action */}
        <div className="flex items-center justify-between pt-2">
          <div className="text-[11px] text-neutral-400">
            Queries executed deterministically via in-process DuckDB engine.
          </div>
          <button
            onClick={handleExecute}
            disabled={loading}
            className="flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded bg-neutral-100 hover:bg-white text-neutral-900 transition-colors disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>{loading ? "Executing..." : "Run Analysis"}</span>
          </button>
        </div>
      </div>

      {/* Error Message */}
      {error && (
        <div className="p-3 rounded-lg border border-rose-900/50 bg-rose-950/20 text-rose-300 text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Results View */}
      {result && (
        <div className="space-y-4">
          {/* Query Execution Status Bar */}
          <div className="flex items-center justify-between p-3 rounded-lg border border-neutral-800 bg-[#19191b] text-xs">
            <div className="flex items-center gap-3">
              <span className="font-mono text-neutral-200">
                {(result.returned_rows ?? result.result_rows_count ?? (result.rows?.length || 0)).toLocaleString()} rows returned
              </span>
              <span className="text-neutral-500">·</span>
              <span className="text-neutral-400">
                Total matching: {(result.total_rows ?? result.total_matching_records ?? 0).toLocaleString()} rows
              </span>
              {result.total_matching_records !== undefined && result.total_matching_records !== result.total_rows && (
                <>
                  <span className="text-neutral-500">·</span>
                  <span className="text-neutral-500 text-[11px]">
                    ({result.total_matching_records.toLocaleString()} raw records analyzed)
                  </span>
                </>
              )}
            </div>
            <div className="flex items-center gap-1.5 font-mono text-neutral-400 text-[11px]">
              <Clock className="w-3.5 h-3.5" />
              <span>{result.execution_duration_ms.toFixed(1)} ms</span>
            </div>
          </div>

          {/* Warnings Bar */}
          {result.warnings && result.warnings.length > 0 && (
            <div className="p-3 rounded-lg border border-amber-900/50 bg-amber-950/20 text-amber-300 text-xs space-y-1">
              <div className="flex items-center gap-1.5 font-semibold">
                <AlertTriangle className="w-4 h-4" />
                <span>Analytical Engine Notice:</span>
              </div>
              <ul className="list-disc list-inside text-[11px] space-y-0.5 pl-1">
                {result.warnings.map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Correlation Specific Result Display */}
          {result.statistics?.correlation && (
            <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-3">
              <div className="text-xs font-semibold text-neutral-200">
                Correlation Statistics: {result.statistics.correlation.x_column} vs{" "}
                {result.statistics.correlation.y_column}
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
                <div className="p-2.5 rounded bg-[#141415] border border-neutral-800">
                  <div className="text-neutral-400 text-[11px]">Coefficient ({result.statistics.correlation.method})</div>
                  <div className="text-lg font-semibold text-neutral-100 mt-1">
                    {result.statistics.correlation.coefficient.toFixed(4)}
                  </div>
                </div>
                <div className="p-2.5 rounded bg-[#141415] border border-neutral-800">
                  <div className="text-neutral-400 text-[11px]">p-value (Significance)</div>
                  <div className="text-lg font-semibold text-neutral-100 mt-1">
                    {result.statistics.correlation.p_value !== null && result.statistics.correlation.p_value !== undefined
                      ? result.statistics.correlation.p_value < 0.0001
                        ? "< 0.0001"
                        : result.statistics.correlation.p_value.toFixed(4)
                      : "N/A"}
                  </div>
                </div>
                <div className="p-2.5 rounded bg-[#141415] border border-neutral-800">
                  <div className="text-neutral-400 text-[11px]">Sample Size</div>
                  <div className="text-lg font-semibold text-neutral-100 mt-1">
                    {result.statistics.correlation.sample_size.toLocaleString()}
                  </div>
                </div>
                <div className="p-2.5 rounded bg-[#141415] border border-neutral-800">
                  <div className="text-neutral-400 text-[11px]">Direction</div>
                  <div className="text-sm font-semibold text-neutral-200 mt-1.5">
                    {result.statistics.correlation.coefficient > 0.3
                      ? "Positive association"
                      : result.statistics.correlation.coefficient < -0.3
                      ? "Negative association"
                      : "Weak / negligible"}
                  </div>
                </div>
              </div>

              {/* Explicit Non-Causal Warning */}
              <div className="p-3 rounded border border-neutral-800 bg-[#141415] text-[11px] text-neutral-400 flex items-start gap-2">
                <Info className="w-4 h-4 text-neutral-400 shrink-0 mt-0.5" />
                <span>{result.statistics.correlation.non_causal_warning}</span>
              </div>
            </div>
          )}

          {/* Statistical Comparison Result Display */}
          {result.statistics?.comparison && (
            <div className="p-4 rounded-lg border border-neutral-800 bg-[#19191b] space-y-3">
              <div className="text-xs font-semibold text-neutral-200">
                Group Comparison: {result.statistics.comparison.metric_column} across{" "}
                {result.statistics.comparison.group_column}
              </div>

              {/* Hypothesis test results if available */}
              {result.statistics.comparison.t_test && (
                <div className="p-3 rounded border border-neutral-800 bg-[#141415] text-xs font-mono grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <div>
                    <span className="text-neutral-400 text-[11px]">Two-Sample t-test:</span>
                    <div className="text-neutral-200">
                      t = {result.statistics.comparison.t_test.t_statistic.toFixed(3)}
                    </div>
                  </div>
                  <div>
                    <span className="text-neutral-400 text-[11px]">p-value:</span>
                    <div className="text-neutral-200">
                      {result.statistics.comparison.t_test.p_value < 0.0001
                        ? "< 0.0001"
                        : result.statistics.comparison.t_test.p_value.toFixed(4)}
                    </div>
                  </div>
                  <div className="col-span-2">
                    <span className="text-neutral-400 text-[11px]">Compared Groups:</span>
                    <div className="text-neutral-300 truncate">
                      {result.statistics.comparison.t_test.group_a} vs{" "}
                      {result.statistics.comparison.t_test.group_b}
                    </div>
                  </div>
                </div>
              )}

              {/* Table of groups */}
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs font-mono border-collapse">
                  <thead>
                    <tr className="border-b border-neutral-800 bg-[#141415] text-neutral-400 text-[11px]">
                      <th className="py-2 px-3">Group</th>
                      <th className="py-2 px-3">Count</th>
                      <th className="py-2 px-3">Mean</th>
                      <th className="py-2 px-3">Median</th>
                      <th className="py-2 px-3">Std Dev</th>
                      <th className="py-2 px-3">Min</th>
                      <th className="py-2 px-3">Max</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-800/60">
                    {Object.entries(result.statistics.comparison.groups).map(([grpName, stats]) => (
                      <tr key={grpName} className="hover:bg-[#202023]">
                        <td className="py-2 px-3 font-semibold text-neutral-200">{grpName}</td>
                        <td className="py-2 px-3">{stats.count.toLocaleString()}</td>
                        <td className="py-2 px-3">{stats.mean?.toFixed(2) ?? "—"}</td>
                        <td className="py-2 px-3">{stats.median?.toFixed(2) ?? "—"}</td>
                        <td className="py-2 px-3">{stats.std?.toFixed(2) ?? "—"}</td>
                        <td className="py-2 px-3">{stats.min?.toFixed(2) ?? "—"}</td>
                        <td className="py-2 px-3">{stats.max?.toFixed(2) ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Result Table for Tabular / Aggregated Rows */}
          {((result.result_rows && result.result_rows.length > 0) || (result.rows && result.rows.length > 0)) && (
            <div className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden">
              <div className="overflow-x-auto max-h-96">
                <table className="w-full text-left text-xs border-collapse">
                  <thead className="sticky top-0 bg-[#141415] border-b border-neutral-800">
                    <tr className="font-mono text-[11px] text-neutral-400">
                      {result.result_columns.map((col) => (
                        <th key={col} className="py-2 px-3 border-r border-neutral-800/80 whitespace-nowrap">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-800/60 font-mono text-[11px] text-neutral-300">
                    {(result.result_rows || result.rows || []).map((row, rIdx) => (
                      <tr key={rIdx} className="hover:bg-[#202023] transition-colors">
                        {result.result_columns.map((col) => {
                          const val = row[col];
                          return (
                            <td key={col} className="py-2 px-3 border-r border-neutral-800/80 whitespace-nowrap">
                              {val === null || val === undefined ? (
                                <span className="text-neutral-500 italic">null</span>
                              ) : typeof val === "number" ? (
                                val % 1 === 0 ? val.toLocaleString() : val.toFixed(2)
                              ) : (
                                String(val)
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
