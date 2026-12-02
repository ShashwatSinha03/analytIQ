"use client";

import React, { useEffect, useMemo, useState } from "react";
import { executeAnalytics } from "@/lib/api";
import {
  DatasetDetailResponse,
  AnalyticsRequest,
  AnalyticsResponse,
  FilterClause,
  FilterOperator,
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
  Download,
  RotateCcw,
  Plus,
  X,
} from "lucide-react";
import { SlidingTabs, TabOption } from "@/components/ui/SlidingTabs";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { ChartSkeleton } from "@/components/ui/Skeleton";
import { TimeSeriesChart } from "@/components/charts/TimeSeriesChart";
import { CategoryBarChart } from "@/components/charts/CategoryBarChart";
import { CorrelationGauge, GroupIntervalPlot } from "@/components/charts/IntervalPlot";
import {
  downloadCsvFile,
  inferAnalyticsChartKind,
} from "@/lib/analytics-helpers";

interface AnalyticsWorkspaceProps {
  dataset: DatasetDetailResponse;
  prefillFilterColumn?: string | null;
  onClearPrefill?: () => void;
}

type AnalysisMode =
  | "aggregation"
  | "timeseries"
  | "correlation"
  | "comparison"
  | "ranking";

type OutputLayout = "split" | "chart" | "table";

export function AnalyticsWorkspace({
  dataset,
  prefillFilterColumn,
  onClearPrefill,
}: AnalyticsWorkspaceProps) {
  const { metadata, profile } = dataset;
  const [mode, setMode] = useState<AnalysisMode>("aggregation");
  const [outputLayout, setOutputLayout] = useState<OutputLayout>("split");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyticsResponse | null>(null);

  const allColumns = useMemo(
    () => profile.columns.map((c) => c.name),
    [profile.columns]
  );
  const numericColumns = useMemo(
    () =>
      profile.columns
        .filter((c) => c.inferred_type === "numeric")
        .map((c) => c.name),
    [profile.columns]
  );
  const metricNumericColumns = useMemo(
    () =>
      profile.columns
        .filter((c) => c.inferred_type === "numeric" && !c.candidate_identifier)
        .map((c) => c.name),
    [profile.columns]
  );
  const preferredNumeric =
    metricNumericColumns.length > 0 ? metricNumericColumns : numericColumns;
  const categoricalColumns = useMemo(
    () =>
      profile.columns
        .filter((c) => c.inferred_type === "categorical")
        .map((c) => c.name),
    [profile.columns]
  );
  const datetimeColumns = useMemo(
    () =>
      profile.columns
        .filter((c) => c.inferred_type === "datetime" || c.candidate_datetime)
        .map((c) => c.name),
    [profile.columns]
  );

  // Mode 1: Aggregation & Grouping
  const [aggFunction, setAggFunction] = useState<AggregationFunction>("average");
  const [aggColumn, setAggColumn] = useState<string>(
    preferredNumeric[0] || allColumns[0] || ""
  );
  const [groupByColumn, setGroupByColumn] = useState<string>(
    categoricalColumns[0] || ""
  );

  // Mode 2: Time Series
  const [timeColumn, setTimeColumn] = useState<string>(
    datetimeColumns[0] || allColumns[0] || ""
  );
  const [timeInterval, setTimeInterval] = useState<TimeInterval>("monthly");
  const [timeAggFunc, setTimeAggFunc] = useState<AggregationFunction>("sum");
  const [timeMetricColumn, setTimeMetricColumn] = useState<string>(
    preferredNumeric[0] || allColumns[0] || ""
  );

  // Mode 3: Correlation
  const [corrX, setCorrX] = useState<string>(preferredNumeric[0] || "");
  const [corrY, setCorrY] = useState<string>(
    preferredNumeric[1] || preferredNumeric[0] || ""
  );
  const [corrMethod, setCorrMethod] = useState<"pearson" | "spearman">("pearson");

  // Mode 4: Group Comparison
  const [compMetric, setCompMetric] = useState<string>(preferredNumeric[0] || "");
  const [compGroup, setCompGroup] = useState<string>(categoricalColumns[0] || "");

  // Mode 5: Ranking
  const [rankPartitionBy, setRankPartitionBy] = useState<string>(
    categoricalColumns[0] || allColumns[0] || ""
  );
  const [rankOrderBy, setRankOrderBy] = useState<string>(
    preferredNumeric[0] || allColumns[0] || ""
  );
  const [rankDirection, setRankDirection] = useState<"desc" | "asc">("desc");
  const [rankTopN, setRankTopN] = useState<number>(10);

  // Filters
  const [filters, setFilters] = useState<FilterClause[]>([]);

  useEffect(() => {
    if (prefillFilterColumn) {
      setFilters((prev) => [
        ...prev,
        { column: prefillFilterColumn, operator: "equals", value: "" },
      ]);
      onClearPrefill?.();
    }
  }, [prefillFilterColumn, onClearPrefill]);

  const addFilter = () => {
    setFilters((prev) => [
      ...prev,
      { column: allColumns[0] || "", operator: "equals", value: "" },
    ]);
  };

  const removeFilter = (idx: number) => {
    setFilters((prev) => prev.filter((_, i) => i !== idx));
  };

  const updateFilter = (idx: number, patch: Partial<FilterClause>) => {
    setFilters((prev) =>
      prev.map((f, i) => {
        if (i !== idx) return f;
        const updated = { ...f, ...patch };
        if (patch.operator === "between" && !Array.isArray(updated.value)) {
          updated.value = ["", ""];
        } else if (
          patch.operator &&
          patch.operator !== "between" &&
          Array.isArray(updated.value)
        ) {
          updated.value = updated.value.join(", ");
        }
        return updated;
      })
    );
  };

  const coerceScalar = (col: string, raw: unknown): unknown => {
    const isNum = numericColumns.includes(col);
    if (isNum && typeof raw === "string" && raw.trim() !== "" && !isNaN(Number(raw))) {
      return Number(raw);
    }
    return raw;
  };

  const handleExecute = async (overrideMode?: AnalysisMode) => {
    const activeMode = overrideMode ?? mode;
    setLoading(true);
    setError(null);

    try {
      const req: AnalyticsRequest = {};

      const activeFilters = filters
        .filter((f) => {
          if (f.operator === "is_null" || f.operator === "is_not_null") return true;
          if (f.operator === "between") {
            return (
              Array.isArray(f.value) &&
              f.value.length === 2 &&
              String(f.value[0] ?? "").trim() !== "" &&
              String(f.value[1] ?? "").trim() !== ""
            );
          }
          return f.value !== undefined && String(f.value).trim() !== "";
        })
        .map((f) => {
          if (f.operator === "between" && Array.isArray(f.value)) {
            return {
              ...f,
              value: [
                coerceScalar(f.column, f.value[0]),
                coerceScalar(f.column, f.value[1]),
              ],
            };
          }
          if (f.operator === "in") {
            const rawList = Array.isArray(f.value)
              ? f.value
              : String(f.value ?? "")
                  .split(",")
                  .map((s) => s.trim())
                  .filter(Boolean);
            return {
              ...f,
              value: rawList.map((item) => coerceScalar(f.column, item)),
            };
          }
          return { ...f, value: coerceScalar(f.column, f.value) };
        });

      if (activeFilters.length > 0) {
        req.filters = activeFilters;
      }

      if (activeMode === "aggregation") {
        req.aggregations = [
          {
            function: aggFunction,
            column: aggFunction === "count" ? null : aggColumn,
            alias: `${aggFunction}_${aggColumn || "rows"}`,
          },
        ];
        if (groupByColumn) {
          req.group_by = [groupByColumn];
          req.sort_by = [
            { column: `${aggFunction}_${aggColumn || "rows"}`, direction: "desc" },
          ];
        }
        req.limit = 50;
      } else if (activeMode === "timeseries") {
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
        req.sort_by = [
          { column: `${timeColumn}_${timeInterval}`, direction: "asc" },
        ];
        req.limit = 100;
      } else if (activeMode === "correlation") {
        req.correlation = {
          x_column: corrX,
          y_column: corrY,
          method: corrMethod,
        };
      } else if (activeMode === "comparison") {
        req.comparison = {
          metric_column: compMetric,
          group_column: compGroup,
        };
      } else if (activeMode === "ranking") {
        req.group_ranking = {
          partition_by: rankPartitionBy
            ? [rankPartitionBy]
            : [categoricalColumns[0] || rankOrderBy],
          order_by: rankOrderBy,
          direction: rankDirection,
          top_n: rankTopN,
          include_rank_in_output: true,
        };
      }

      const res = await executeAnalytics(metadata.dataset_id, req);
      setResult(res);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to execute analytics query."
      );
    } finally {
      setLoading(false);
    }
  };

  const modeTabs: TabOption<AnalysisMode>[] = [
    {
      id: "aggregation",
      label: "Aggregation",
      icon: <Layers className="w-3.5 h-3.5 text-sky-400" />,
    },
    {
      id: "timeseries",
      label: "Time Series",
      icon: <Calendar className="w-3.5 h-3.5 text-amber-400" />,
    },
    {
      id: "correlation",
      label: "Correlation",
      icon: <TrendingUp className="w-3.5 h-3.5 text-emerald-400" />,
    },
    {
      id: "comparison",
      label: "Group Compare",
      icon: <BarChart2 className="w-3.5 h-3.5 text-purple-400" />,
    },
    {
      id: "ranking",
      label: "Top-N Ranking",
      icon: <Sparkles className="w-3.5 h-3.5 text-indigo-400" />,
    },
  ];

  const resultRows = useMemo(
    () => (result ? result.result_rows ?? result.rows ?? [] : []),
    [result]
  );

  const chartKind = useMemo(
    () => (result ? inferAnalyticsChartKind(result) : "none"),
    [result]
  );

  const returnedCount =
    result?.returned_rows ?? result?.result_rows_count ?? resultRows.length;
  const matchedCount = result?.total_rows ?? result?.total_matching_records ?? 0;

  return (
    <div className="space-y-6">
      {/* Mode Navigation & Smart Presets */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <SlidingTabs
          tabs={modeTabs}
          activeTab={mode}
          onChange={(m) => setMode(m)}
          ariaLabel="Analytics query mode"
        />

        {/* Schema-Derived Quick Presets */}
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
          <span className="text-[#71717A] mr-1">Presets:</span>
          {categoricalColumns[0] && preferredNumeric[0] && (
            <button
              type="button"
              onClick={() => {
                setMode("aggregation");
                setAggFunction("sum");
                setAggColumn(preferredNumeric[0]);
                setGroupByColumn(categoricalColumns[0]);
                handleExecute("aggregation");
              }}
              className="px-2.5 py-1 rounded-md cred-well text-[#D4D4D8] hover:text-white hover:border-white/20 transition-colors tactile-btn"
            >
              Sum {preferredNumeric[0]} by {categoricalColumns[0]}
            </button>
          )}
          {datetimeColumns[0] && preferredNumeric[0] && (
            <button
              type="button"
              onClick={() => {
                setMode("timeseries");
                setTimeColumn(datetimeColumns[0]);
                setTimeInterval("monthly");
                setTimeAggFunc("sum");
                setTimeMetricColumn(preferredNumeric[0]);
                handleExecute("timeseries");
              }}
              className="px-2.5 py-1 rounded-md cred-well text-[#D4D4D8] hover:text-white hover:border-white/20 transition-colors tactile-btn"
            >
              Monthly {preferredNumeric[0]}
            </button>
          )}
          {preferredNumeric.length >= 2 && (
            <button
              type="button"
              onClick={() => {
                setMode("correlation");
                setCorrX(preferredNumeric[0]);
                setCorrY(preferredNumeric[1]);
                setCorrMethod("pearson");
                handleExecute("correlation");
              }}
              className="px-2.5 py-1 rounded-md cred-well text-[#D4D4D8] hover:text-white hover:border-white/20 transition-colors tactile-btn"
            >
              {preferredNumeric[0]} vs {preferredNumeric[1]}
            </button>
          )}
        </div>
      </div>

      {/* Query Configuration Workbench */}
      <div className="p-5 rounded-xl cred-card space-y-4">
        {mode === "aggregation" && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Aggregation Function
              </label>
              <select
                value={aggFunction}
                onChange={(e) =>
                  setAggFunction(e.target.value as AggregationFunction)
                }
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                <option value="count">Count (*)</option>
                <option value="sum">Sum</option>
                <option value="average">Average (Mean)</option>
                <option value="median">Median</option>
                <option value="minimum">Minimum</option>
                <option value="maximum">Maximum</option>
                <option value="standard_deviation">Std Deviation</option>
                <option value="count_distinct">Count Distinct</option>
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Target Column
              </label>
              <select
                value={aggColumn}
                disabled={aggFunction === "count"}
                onChange={(e) => setAggColumn(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none disabled:opacity-40"
              >
                {aggFunction === "count_distinct" || aggFunction === "count"
                  ? allColumns.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))
                  : numericColumns.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Group By Dimension
              </label>
              <select
                value={groupByColumn}
                onChange={(e) => setGroupByColumn(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                <option value="">None (Global Aggregate)</option>
                {allColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}

        {mode === "timeseries" && (
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3.5">
            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Datetime Column
              </label>
              <select
                value={timeColumn}
                onChange={(e) => setTimeColumn(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                {datetimeColumns.length > 0
                  ? datetimeColumns.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))
                  : allColumns.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Interval Granularity
              </label>
              <select
                value={timeInterval}
                onChange={(e) => setTimeInterval(e.target.value as TimeInterval)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
                <option value="monthly">Monthly</option>
                <option value="quarterly">Quarterly</option>
                <option value="yearly">Yearly</option>
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Metric Function
              </label>
              <select
                value={timeAggFunc}
                onChange={(e) =>
                  setTimeAggFunc(e.target.value as AggregationFunction)
                }
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                <option value="sum">Sum</option>
                <option value="average">Average</option>
                <option value="count">Record Count</option>
                <option value="minimum">Minimum</option>
                <option value="maximum">Maximum</option>
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Metric Column
              </label>
              <select
                value={timeMetricColumn}
                disabled={timeAggFunc === "count"}
                onChange={(e) => setTimeMetricColumn(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none disabled:opacity-40"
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
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                X Variable (Numeric)
              </label>
              <select
                value={corrX}
                onChange={(e) => setCorrX(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Y Variable (Numeric)
              </label>
              <select
                value={corrY}
                onChange={(e) => setCorrY(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Correlation Method
              </label>
              <select
                value={corrMethod}
                onChange={(e) =>
                  setCorrMethod(e.target.value as "pearson" | "spearman")
                }
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                <option value="pearson">Pearson (Linear)</option>
                <option value="spearman">Spearman (Rank Monotonic)</option>
              </select>
            </div>
          </div>
        )}

        {mode === "comparison" && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Metric Column (Numeric)
              </label>
              <select
                value={compMetric}
                onChange={(e) => setCompMetric(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Group By Dimension
              </label>
              <select
                value={compGroup}
                onChange={(e) => setCompGroup(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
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
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Partition By Group
              </label>
              <select
                value={rankPartitionBy}
                onChange={(e) => setRankPartitionBy(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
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

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Order By Metric
              </label>
              <select
                value={rankOrderBy}
                onChange={(e) => setRankOrderBy(e.target.value)}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                {numericColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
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

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Sort Order
              </label>
              <select
                value={rankDirection}
                onChange={(e) =>
                  setRankDirection(e.target.value as "desc" | "asc")
                }
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              >
                <option value="desc">Highest First (Descending)</option>
                <option value="asc">Lowest First (Ascending)</option>
              </select>
            </div>

            <div>
              <label className="block text-[10px] font-mono uppercase tracking-wider text-[#71717A] mb-1.5">
                Top N per Group
              </label>
              <input
                type="number"
                min={1}
                max={500}
                value={rankTopN}
                onChange={(e) => setRankTopN(Number(e.target.value))}
                className="w-full text-xs font-mono cred-well rounded-lg px-3 py-2 text-[#F4F4F6] focus:outline-none"
              />
            </div>
          </div>
        )}

        {/* Adaptive WHERE Filter Builder */}
        <div className="pt-3 border-t border-white/[0.07] space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-mono uppercase tracking-wider text-[#71717A]">
              Row Filters ({filters.length})
            </span>
            <button
              type="button"
              onClick={addFilter}
              className="inline-flex items-center gap-1 text-[11px] font-mono text-[#D4D4D8] hover:text-white px-2.5 py-1 rounded-lg cred-well hover:border-white/20 transition-colors tactile-btn"
            >
              <Plus className="w-3 h-3" />
              <span>Add Filter</span>
            </button>
          </div>

          {filters.map((flt, idx) => (
            <div
              key={idx}
              className="flex flex-wrap sm:flex-nowrap items-center gap-2 p-2 rounded-lg cred-well"
            >
              <select
                value={flt.column}
                onChange={(e) => updateFilter(idx, { column: e.target.value })}
                aria-label="Filter column"
                className="text-xs font-mono bg-[#18181E] border border-white/10 rounded-md px-2.5 py-1.5 text-[#F4F4F6]"
              >
                {allColumns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>

              <select
                value={flt.operator}
                onChange={(e) =>
                  updateFilter(idx, {
                    operator: e.target.value as FilterOperator,
                  })
                }
                aria-label="Filter operator"
                className="text-xs font-mono bg-[#18181E] border border-white/10 rounded-md px-2.5 py-1.5 text-[#F4F4F6]"
              >
                <option value="equals">= equals</option>
                <option value="not_equals">≠ not equals</option>
                <option value="greater_than">&gt; greater</option>
                <option value="greater_than_or_equal">≥ greater/eq</option>
                <option value="less_than">&lt; less</option>
                <option value="less_than_or_equal">≤ less/eq</option>
                <option value="contains">contains</option>
                <option value="starts_with">starts with</option>
                <option value="between">between [a, b]</option>
                <option value="in">in (a, b, ...)</option>
                <option value="is_null">is null</option>
                <option value="is_not_null">is not null</option>
              </select>

              {flt.operator === "between" ? (
                <div className="flex items-center gap-1.5 flex-1 min-w-[180px]">
                  <input
                    type="text"
                    placeholder="Min..."
                    value={Array.isArray(flt.value) ? String(flt.value[0] ?? "") : ""}
                    onChange={(e) => {
                      const prev = Array.isArray(flt.value) ? flt.value : ["", ""];
                      updateFilter(idx, { value: [e.target.value, prev[1] ?? ""] });
                    }}
                    className="w-1/2 text-xs font-mono bg-[#18181E] border border-white/10 rounded-md px-2.5 py-1.5 text-[#F4F4F6]"
                  />
                  <span className="text-[10px] font-mono text-[#71717A]">to</span>
                  <input
                    type="text"
                    placeholder="Max..."
                    value={Array.isArray(flt.value) ? String(flt.value[1] ?? "") : ""}
                    onChange={(e) => {
                      const prev = Array.isArray(flt.value) ? flt.value : ["", ""];
                      updateFilter(idx, { value: [prev[0] ?? "", e.target.value] });
                    }}
                    className="w-1/2 text-xs font-mono bg-[#18181E] border border-white/10 rounded-md px-2.5 py-1.5 text-[#F4F4F6]"
                  />
                </div>
              ) : flt.operator !== "is_null" && flt.operator !== "is_not_null" ? (
                <input
                  type="text"
                  placeholder={
                    flt.operator === "in"
                      ? "Comma-separated values (e.g. Enterprise, SMB)..."
                      : "Filter value..."
                  }
                  value={String(flt.value ?? "")}
                  onChange={(e) => updateFilter(idx, { value: e.target.value })}
                  className="flex-1 min-w-[160px] text-xs font-mono bg-[#18181E] border border-white/10 rounded-md px-2.5 py-1.5 text-[#F4F4F6]"
                />
              ) : (
                <span className="flex-1 text-[11px] font-mono text-[#71717A] px-2">
                  Matches SQL NULL predicate
                </span>
              )}

              <button
                type="button"
                onClick={() => removeFilter(idx)}
                aria-label="Remove filter"
                className="text-[#71717A] hover:text-rose-400 p-1.5 rounded-md hover:bg-white/5 transition-colors"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>

        {/* Execute Row */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2">
          <div className="text-[11px] font-mono text-[#71717A]">
            Null-safe DuckDB SQL compiler · Bounded pagination · Deterministic counts
          </div>
          <button
            type="button"
            onClick={() => handleExecute()}
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff] transition-all tactile-btn disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>{loading ? "Executing..." : "Run Analysis"}</span>
          </button>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div
          role="alert"
          className="p-3.5 rounded-xl border border-rose-500/30 bg-rose-950/25 text-rose-300 text-xs flex items-center gap-2"
        >
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Loading Skeleton */}
      {loading && <ChartSkeleton />}

      {/* Results View */}
      {!loading && result && (
        <div className="space-y-4 animate-fade-up">
          {/* Exact Provenance Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl cred-surface text-xs">
            <div className="flex flex-wrap items-center gap-3 font-mono tabular-nums">
              <span className="px-2 py-0.5 rounded cred-well text-[#F4F4F6]">
                {returnedCount.toLocaleString()} returned
              </span>
              <span className="text-[#A1A1AA]">
                Total matched:{" "}
                <strong className="text-[#F4F4F6]">
                  {matchedCount.toLocaleString()}
                </strong>
              </span>
              {result.total_matching_records !== undefined &&
                result.total_matching_records !== matchedCount && (
                  <span className="text-[#71717A] text-[11px]">
                    ({result.total_matching_records.toLocaleString()} underlying records)
                  </span>
                )}
            </div>

            <div className="flex items-center gap-2">
              {resultRows.length > 0 && (
                <>
                  <div className="inline-flex items-center rounded-lg cred-well p-0.5 text-[11px] font-mono">
                    {(["split", "chart", "table"] as OutputLayout[]).map((layout) => (
                      <button
                        key={layout}
                        type="button"
                        onClick={() => setOutputLayout(layout)}
                        className={`px-2 py-1 rounded capitalize transition-colors ${
                          outputLayout === layout
                            ? "bg-[#22222A] text-[#F4F4F6]"
                            : "text-[#71717A] hover:text-[#D4D4D8]"
                        }`}
                      >
                        {layout}
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      downloadCsvFile(
                        `analytiq_${mode}_results.csv`,
                        result.result_columns,
                        resultRows
                      )
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg cred-well text-[11px] font-mono text-[#D4D4D8] hover:text-white transition-colors tactile-btn"
                  >
                    <Download className="w-3 h-3" />
                    <span>CSV</span>
                  </button>
                </>
              )}

              <div className="inline-flex items-center gap-1.5 font-mono text-emerald-400 text-[11px] px-2 py-1 rounded-md cred-well tabular-nums">
                <Clock className="w-3 h-3" />
                <span>{result.execution_duration_ms.toFixed(1)} ms</span>
              </div>
            </div>
          </div>

          {/* Warnings */}
          {result.warnings && result.warnings.length > 0 && (
            <div className="p-3.5 rounded-xl border border-amber-500/30 bg-amber-950/20 text-amber-300 text-xs space-y-1">
              <div className="flex items-center gap-1.5 font-semibold">
                <AlertTriangle className="w-4 h-4" />
                <span>Analytical Engine Notice</span>
              </div>
              <ul className="list-disc list-inside text-[11px] space-y-0.5 pl-1">
                {result.warnings.map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Correlation View */}
          {(result.statistics?.analysis_type === "correlation" ||
            result.statistics?.analysis_type === "covariance") && (
            <div className="p-5 rounded-xl cred-card space-y-4">
              <div className="flex items-center justify-between">
                <div className="font-display text-sm font-bold text-[#F4F4F6]">
                  Correlation:{" "}
                  {String(
                    resultRows[0]?.x_column ??
                      result.selected_columns?.[0] ??
                      corrX
                  )}{" "}
                  vs{" "}
                  {String(
                    resultRows[0]?.y_column ??
                      result.selected_columns?.[1] ??
                      corrY
                  )}
                </div>
                <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded cred-well text-[#A1A1AA]">
                  {result.statistics.method ?? "pearson"}
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
                <SpotlightCard className="!p-3.5">
                  <div className="text-[#71717A] text-[10px] uppercase">
                    Coefficient
                  </div>
                  <div className="text-xl font-bold text-[#F4F4F6] mt-1 tabular-nums">
                    {typeof result.statistics.coefficient === "number"
                      ? result.statistics.coefficient.toFixed(4)
                      : "N/A"}
                  </div>
                </SpotlightCard>
                <SpotlightCard className="!p-3.5">
                  <div className="text-[#71717A] text-[10px] uppercase">
                    p-value
                  </div>
                  <div className="text-xl font-bold text-sky-400 mt-1 tabular-nums">
                    {typeof result.statistics.p_value === "number"
                      ? result.statistics.p_value < 0.0001
                        ? "< 0.0001"
                        : result.statistics.p_value.toFixed(4)
                      : "N/A"}
                  </div>
                </SpotlightCard>
                <SpotlightCard className="!p-3.5">
                  <div className="text-[#71717A] text-[10px] uppercase">
                    Sample Size (N)
                  </div>
                  <div className="text-xl font-bold text-[#F4F4F6] mt-1 tabular-nums">
                    {(result.statistics.sample_size ?? 0).toLocaleString()}
                  </div>
                </SpotlightCard>
                <SpotlightCard className="!p-3.5">
                  <div className="text-[#71717A] text-[10px] uppercase">
                    Association
                  </div>
                  <div className="text-sm font-semibold text-[#D4D4D8] mt-2">
                    {typeof result.statistics.coefficient === "number"
                      ? result.statistics.coefficient > 0.3
                        ? "Positive"
                        : result.statistics.coefficient < -0.3
                        ? "Negative"
                        : "Weak / flat"
                      : "Undefined"}
                  </div>
                </SpotlightCard>
              </div>

              {typeof result.statistics.coefficient === "number" && (
                <CorrelationGauge
                  coefficient={result.statistics.coefficient}
                  method={result.statistics.method}
                />
              )}

              <div className="p-3 rounded-lg cred-well text-[11px] text-[#A1A1AA] flex items-start gap-2">
                <Info className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />
                <span>{result.statistics.interpretation}</span>
              </div>
            </div>
          )}

          {/* Group Comparison View */}
          {result.statistics?.analysis_type === "group_comparison" && (
            <div className="p-5 rounded-xl cred-card space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div className="font-display text-sm font-bold text-[#F4F4F6]">
                  Group Comparison:{" "}
                  {result.selected_columns?.[0] ?? compMetric} across{" "}
                  {result.selected_columns?.[1] ?? compGroup}
                </div>
                <span className="text-[11px] font-mono text-[#A1A1AA]">
                  N = {(result.statistics.sample_size ?? 0).toLocaleString()}
                </span>
              </div>

              {outputLayout !== "table" && resultRows.length > 0 && (
                <GroupIntervalPlot
                  groups={Object.fromEntries(
                    resultRows.map((r) => [
                      String(r.group_value ?? "<null>"),
                      {
                        count: Number(r.count ?? 0),
                        mean: typeof r.mean === "number" ? r.mean : null,
                        median: typeof r.median === "number" ? r.median : null,
                        std: typeof r.std === "number" ? r.std : null,
                        min: typeof r.min === "number" ? r.min : null,
                        max: typeof r.max === "number" ? r.max : null,
                      },
                    ])
                  )}
                  metricColumn={result.selected_columns?.[0] ?? compMetric}
                />
              )}

              {outputLayout !== "chart" && (
                <div className="overflow-x-auto rounded-lg border border-white/[0.07]">
                  <table className="w-full text-left text-xs font-mono border-collapse">
                    <thead>
                      <tr className="border-b border-white/[0.07] bg-[#0C0C0F] text-[#71717A] text-[10px] uppercase">
                        <th className="py-2.5 px-3">Group</th>
                        <th className="py-2.5 px-3">Count</th>
                        <th className="py-2.5 px-3">Mean</th>
                        <th className="py-2.5 px-3">Median</th>
                        <th className="py-2.5 px-3">Std Dev</th>
                        <th className="py-2.5 px-3">Min</th>
                        <th className="py-2.5 px-3">Max</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.05] tabular-nums">
                      {resultRows.map((row, idx) => (
                        <tr key={idx} className="hover:bg-white/[0.03]">
                          <td className="py-2 px-3 font-semibold text-[#F4F4F6]">
                            {String(row.group_value ?? "<null>")}
                          </td>
                          <td className="py-2 px-3">
                            {Number(row.count ?? 0).toLocaleString()}
                          </td>
                          <td className="py-2 px-3">
                            {typeof row.mean === "number" ? row.mean.toFixed(2) : "—"}
                          </td>
                          <td className="py-2 px-3">
                            {typeof row.median === "number" ? row.median.toFixed(2) : "—"}
                          </td>
                          <td className="py-2 px-3">
                            {typeof row.std === "number" ? row.std.toFixed(2) : "—"}
                          </td>
                          <td className="py-2 px-3">
                            {typeof row.min === "number" ? row.min.toFixed(2) : "—"}
                          </td>
                          <td className="py-2 px-3">
                            {typeof row.max === "number" ? row.max.toFixed(2) : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div className="p-3 rounded-lg cred-well text-[11px] text-[#A1A1AA] flex items-start gap-2">
                <Info className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />
                <span>{result.statistics.interpretation}</span>
              </div>
            </div>
          )}

          {/* Tabular / Visualized Results (Aggregation, Time Series, Ranking) */}
          {result.statistics?.analysis_type !== "correlation" &&
            result.statistics?.analysis_type !== "covariance" &&
            result.statistics?.analysis_type !== "group_comparison" &&
            (resultRows.length === 0 ? (
              <div className="p-8 rounded-xl cred-card text-center space-y-3">
                <div className="font-display text-sm font-semibold text-[#F4F4F6]">
                  0 rows satisfied the query predicates
                </div>
                <p className="text-xs text-[#A1A1AA] max-w-md mx-auto">
                  The deterministic filter returned zero matching records. Adjust or clear active filters to broaden the query.
                </p>
                {filters.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setFilters([])}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono rounded-lg cred-well text-[#D4D4D8] hover:text-white tactile-btn"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    <span>Clear Filters</span>
                  </button>
                )}
              </div>
            ) : (
              <div className="space-y-4">
                {outputLayout !== "table" && chartKind === "timeseries" && (
                  <TimeSeriesChart
                    rows={resultRows}
                    xKey={result.result_columns[0]}
                    yKey={result.result_columns[1]}
                  />
                )}

                {outputLayout !== "table" && chartKind === "bar" && (
                  <CategoryBarChart
                    rows={resultRows}
                    labelKey={result.result_columns[0]}
                    valueKey={result.result_columns[1]}
                  />
                )}

                {outputLayout !== "chart" && (
                  <div className="rounded-xl cred-surface overflow-hidden">
                    <div className="overflow-x-auto max-h-96">
                      <table className="w-full text-left text-xs border-collapse">
                        <thead className="sticky top-0 bg-[#0C0C0F] border-b border-white/[0.08]">
                          <tr className="font-mono text-[10px] uppercase tracking-wider text-[#A1A1AA]">
                            {result.result_columns.map((col) => (
                              <th
                                key={col}
                                className="py-2.5 px-3.5 border-r border-white/[0.06] whitespace-nowrap"
                              >
                                {col}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-white/[0.05] font-mono text-[11px] text-[#D4D4D8] tabular-nums">
                          {resultRows.map((row, rIdx) => (
                            <tr
                              key={rIdx}
                              className="hover:bg-white/[0.04] transition-colors"
                            >
                              {result.result_columns.map((col) => {
                                const val = row[col];
                                return (
                                  <td
                                    key={col}
                                    className="py-2 px-3.5 border-r border-white/[0.05] whitespace-nowrap"
                                  >
                                    {val === null || val === undefined ? (
                                      <span className="px-1.5 py-0.2 rounded bg-white/[0.04] text-[#71717A] italic text-[10px]">
                                        null
                                      </span>
                                    ) : typeof val === "number" ? (
                                      val % 1 === 0
                                        ? val.toLocaleString()
                                        : val.toFixed(2)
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
            ))}
        </div>
      )}
    </div>
  );
}
