"use client";

import React, { useState, useEffect, useCallback } from "react";
import { getDatasetPreview } from "@/lib/api";
import { DatasetPreviewResponse } from "@/types/api";
import { ChevronLeft, ChevronRight, RefreshCw, AlertCircle } from "lucide-react";

interface DataExplorerProps {
  datasetId: string;
}

export function DataExplorer({ datasetId }: DataExplorerProps) {
  const [data, setData] = useState<DatasetPreviewResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [offset, setOffset] = useState<number>(0);
  const [limit, setLimit] = useState<number>(50);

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

  return (
    <div className="space-y-4">
      {/* Header Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 rounded-lg border border-neutral-800 bg-[#19191b]">
        <div className="flex items-center gap-3">
          <div className="text-xs text-neutral-400">
            Showing <span className="font-mono text-neutral-200">{currentStart.toLocaleString()}</span> to{" "}
            <span className="font-mono text-neutral-200">{currentEnd.toLocaleString()}</span> of{" "}
            <span className="font-mono text-neutral-200">{totalRows.toLocaleString()}</span> rows
          </div>
          {loading && (
            <div className="flex items-center gap-1.5 text-xs text-neutral-400">
              <RefreshCw className="w-3.5 h-3.5 animate-spin text-neutral-400" />
              <span>Fetching...</span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1 text-xs text-neutral-400">
            <span>Rows per page:</span>
            <select
              value={limit}
              onChange={(e) => handleLimitChange(Number(e.target.value))}
              className="text-xs bg-[#141415] border border-neutral-700/80 rounded px-2 py-1 text-neutral-200 focus:outline-none"
            >
              <option value={25}>25</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
          </div>

          <div className="flex items-center gap-1">
            <button
              onClick={handlePrev}
              disabled={!hasPrev || loading}
              className="p-1 rounded bg-[#141415] border border-neutral-700/80 text-neutral-300 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-neutral-800 transition-colors"
              title="Previous page"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              onClick={handleNext}
              disabled={!hasNext || loading}
              className="p-1 rounded bg-[#141415] border border-neutral-700/80 text-neutral-300 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-neutral-800 transition-colors"
              title="Next page"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-3 rounded-lg border border-rose-900/50 bg-rose-950/20 text-rose-300 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Paginated Table View */}
      <div className="rounded-lg border border-neutral-800 bg-[#19191b] overflow-hidden">
        <div className="overflow-x-auto max-h-[640px]">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="sticky top-0 z-10 bg-[#141415] border-b border-neutral-800 shadow-sm">
              <tr className="font-mono text-[11px] text-neutral-400">
                <th className="py-2.5 px-3 border-r border-neutral-800/80 w-12 text-center text-neutral-400">#</th>
                {data?.columns.map((col) => (
                  <th key={col} className="py-2.5 px-4 font-medium border-r border-neutral-800/80 whitespace-nowrap">
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-800/60 font-mono text-[11px] text-neutral-300">
              {data && data.rows.length > 0 ? (
                data.rows.map((row, rowIdx) => (
                  <tr key={rowIdx} className="hover:bg-[#202023] transition-colors">
                    <td className="py-2 px-3 border-r border-neutral-800/80 text-center text-neutral-400 select-none">
                      {offset + rowIdx + 1}
                    </td>
                    {data.columns.map((col) => {
                      const val = row[col];
                      const isNull = val === null || val === undefined;
                      return (
                        <td
                          key={col}
                          className="py-2 px-4 border-r border-neutral-800/80 whitespace-nowrap max-w-xs truncate"
                          title={isNull ? "null" : String(val)}
                        >
                          {isNull ? (
                            <span className="text-neutral-400 italic">null</span>
                          ) : typeof val === "boolean" ? (
                            <span className={val ? "text-emerald-400" : "text-rose-400"}>
                              {val ? "true" : "false"}
                            </span>
                          ) : (
                            String(val)
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))
              ) : !loading ? (
                <tr>
                  <td colSpan={data?.columns.length ? data.columns.length + 1 : 1} className="py-12 text-center text-neutral-400">
                    No records found in this dataset.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
