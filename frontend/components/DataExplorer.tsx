"use client";

import React, { useState, useEffect, useCallback } from "react";
import { getDatasetPreview } from "@/lib/api";
import { DatasetPreviewResponse } from "@/types/api";
import {
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  AlertCircle,
  Download,
} from "lucide-react";
import { DataGridSkeleton } from "@/components/ui/Skeleton";
import { InspectorDrawer } from "@/components/ui/InspectorDrawer";
import { downloadCsvFile } from "@/lib/analytics-helpers";

interface DataExplorerProps {
  datasetId: string;
  datasetName?: string;
}

export function DataExplorer({ datasetId, datasetName }: DataExplorerProps) {
  const [data, setData] = useState<DatasetPreviewResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [offset, setOffset] = useState<number>(0);
  const [limit, setLimit] = useState<number>(50);
  const [selectedRow, setSelectedRow] = useState<{
    index: number;
    record: Record<string, unknown>;
  } | null>(null);

  const fetchData = useCallback(
    async (currentOffset: number, currentLimit: number) => {
      setLoading(true);
      setError(null);
      try {
        const res = await getDatasetPreview(datasetId, currentLimit, currentOffset);
        setData(res);
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to load dataset preview.");
      } finally {
        setLoading(false);
      }
    },
    [datasetId]
  );

  useEffect(() => {
    setOffset(0);
    setSelectedRow(null);
  }, [datasetId]);

  useEffect(() => {
    fetchData(offset, limit);
  }, [fetchData, offset, limit]);

  const totalRows = data?.total_rows ?? 0;
  const currentStart = totalRows === 0 ? 0 : offset + 1;
  const currentEnd = Math.min(offset + limit, totalRows);
  const hasNext = offset + limit < totalRows;
  const hasPrev = offset > 0;

  const handleNext = () => {
    if (hasNext) setOffset((prev) => prev + limit);
  };

  const handlePrev = () => {
    if (hasPrev) setOffset((prev) => Math.max(0, prev - limit));
  };

  const handleLimitChange = (newLimit: number) => {
    setLimit(newLimit);
    setOffset(0);
  };

  const handleExportCsv = () => {
    if (!data || data.rows.length === 0) return;
    const baseName = (datasetName || datasetId).replace(/\.[^.]+$/, "");
    downloadCsvFile(
      `${baseName}_rows_${currentStart}_to_${currentEnd}.csv`,
      data.columns,
      data.rows
    );
  };

  return (
    <div className="space-y-4">
      {/* Header Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 rounded-xl cred-surface">
        <div className="flex items-center gap-3">
          <div className="text-xs text-[#A1A1AA] font-mono tabular-nums">
            Showing{" "}
            <span className="text-[#F4F4F6] font-semibold">
              {currentStart.toLocaleString()}–{currentEnd.toLocaleString()}
            </span>{" "}
            of{" "}
            <span className="text-[#F4F4F6] font-semibold">
              {totalRows.toLocaleString()}
            </span>{" "}
            rows
          </div>
          {loading && (
            <div className="flex items-center gap-1.5 text-[11px] font-mono text-sky-400">
              <RefreshCw className="w-3 h-3 animate-spin" />
              <span>Syncing page...</span>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {data && data.rows.length > 0 && (
            <button
              type="button"
              onClick={handleExportCsv}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-[11px] font-mono rounded-lg cred-well text-[#D4D4D8] hover:text-white hover:border-white/20 transition-colors tactile-btn"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export Page CSV</span>
            </button>
          )}

          <div className="flex items-center gap-1.5 text-xs text-[#A1A1AA]">
            <span className="text-[11px] font-mono">Page size:</span>
            <select
              value={limit}
              onChange={(e) => handleLimitChange(Number(e.target.value))}
              aria-label="Rows per page"
              className="text-xs font-mono cred-well rounded-lg px-2 py-1 text-[#F4F4F6] focus:outline-none"
            >
              <option value={25}>25</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
          </div>

          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={handlePrev}
              disabled={!hasPrev || loading}
              aria-label="Previous page"
              className="p-1.5 rounded-lg cred-well text-[#D4D4D8] disabled:opacity-35 disabled:cursor-not-allowed hover:border-white/20 transition-colors tactile-btn"
              title="Previous page"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={handleNext}
              disabled={!hasNext || loading}
              aria-label="Next page"
              className="p-1.5 rounded-lg cred-well text-[#D4D4D8] disabled:opacity-35 disabled:cursor-not-allowed hover:border-white/20 transition-colors tactile-btn"
              title="Next page"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div
          role="alert"
          className="p-3 rounded-xl border border-rose-500/30 bg-rose-950/25 text-rose-300 text-xs flex items-center gap-2"
        >
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Paginated Table View */}
      <div className="rounded-xl cred-surface overflow-hidden">
        {loading && !data ? (
          <DataGridSkeleton cols={6} rows={10} />
        ) : (
          <div className="overflow-x-auto max-h-[640px]">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="sticky top-0 z-10 bg-[#0C0C0F] border-b border-white/[0.08]">
                <tr className="font-mono text-[11px] text-[#A1A1AA]">
                  <th className="sticky left-0 z-20 bg-[#0C0C0F] py-2.5 px-3 border-r border-white/[0.07] w-12 text-center text-[#71717A]">
                    #
                  </th>
                  {data?.columns.map((col) => (
                    <th
                      key={col}
                      className="py-2.5 px-4 font-semibold border-r border-white/[0.06] whitespace-nowrap"
                    >
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05] font-mono text-[11px] text-[#D4D4D8]">
                {data && data.rows.length > 0 ? (
                  data.rows.map((row, rowIdx) => {
                    const rowNumber = offset + rowIdx + 1;
                    return (
                      <tr
                        key={rowIdx}
                        onClick={() =>
                          setSelectedRow({ index: rowNumber, record: row })
                        }
                        className="hover:bg-white/[0.04] cursor-pointer transition-colors"
                      >
                        <td className="sticky left-0 bg-[#101014] py-2 px-3 border-r border-white/[0.07] text-center text-[#71717A] select-none tabular-nums">
                          {rowNumber}
                        </td>
                        {data.columns.map((col) => {
                          const val = row[col];
                          const isNull = val === null || val === undefined;
                          const isEmpty = val === "";
                          return (
                            <td
                              key={col}
                              className="py-2 px-4 border-r border-white/[0.05] whitespace-nowrap max-w-xs truncate tabular-nums"
                              title={isNull ? "null" : String(val)}
                            >
                              {isNull ? (
                                <span className="inline-block px-1.5 py-0.2 rounded bg-white/[0.04] border border-white/[0.07] text-[#71717A] italic text-[10px]">
                                  null
                                </span>
                              ) : isEmpty ? (
                                <span className="inline-block px-1.5 py-0.2 rounded bg-amber-500/10 border border-amber-500/20 text-amber-300 text-[10px]">
                                  empty
                                </span>
                              ) : typeof val === "boolean" ? (
                                <span
                                  className={
                                    val ? "text-emerald-400" : "text-rose-400"
                                  }
                                >
                                  {val ? "true" : "false"}
                                </span>
                              ) : (
                                String(val)
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })
                ) : !loading ? (
                  <tr>
                    <td
                      colSpan={
                        data?.columns.length ? data.columns.length + 1 : 1
                      }
                      className="py-12 text-center text-[#A1A1AA] font-sans"
                    >
                      No records found in this dataset.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Row Inspector Drawer */}
      <InspectorDrawer
        isOpen={Boolean(selectedRow)}
        onClose={() => setSelectedRow(null)}
        title={`Row #${selectedRow?.index ?? ""}`}
        subtitle={`${data?.columns.length ?? 0} fields inspected`}
      >
        {selectedRow && (
          <div className="space-y-2.5">
            {Object.entries(selectedRow.record).map(([key, val]) => {
              const isNull = val === null || val === undefined;
              return (
                <div
                  key={key}
                  className="p-3 rounded-xl cred-well flex flex-col gap-1 text-xs font-mono"
                >
                  <span className="text-[10px] uppercase tracking-wider text-[#71717A]">
                    {key}
                  </span>
                  {isNull ? (
                    <span className="text-[#71717A] italic">null</span>
                  ) : (
                    <span className="text-[#F4F4F6] break-words">
                      {String(val)}
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </InspectorDrawer>
    </div>
  );
}
