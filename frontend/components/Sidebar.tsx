"use client";

import React, { useState } from "react";
import { DatasetMetadata } from "@/types/api";
import { Database, Plus, Trash2, ChevronRight, FileSpreadsheet } from "lucide-react";

interface SidebarProps {
  datasets: DatasetMetadata[];
  selectedDatasetId: string | null;
  onSelectDataset: (id: string) => void;
  onOpenUploadModal: () => void;
  onDeleteDataset: (id: string) => void;
  loading?: boolean;
}

export function Sidebar({
  datasets,
  selectedDatasetId,
  onSelectDataset,
  onOpenUploadModal,
  onDeleteDataset,
  loading,
}: SidebarProps) {
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + " " + sizes[i];
  };

  return (
    <aside className="w-72 shrink-0 border-r border-neutral-800 bg-[#0f0f10] flex flex-col h-screen select-none">
      {/* Brand Header */}
      <div className="h-16 px-5 border-b border-neutral-800 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded bg-neutral-100 flex items-center justify-center font-bold text-neutral-950 text-sm">
            Q
          </div>
          <div>
            <span className="font-semibold text-sm tracking-tight text-neutral-100">AnalytIQ</span>
            <span className="block text-[10px] text-neutral-400 font-mono">Investigation Engine</span>
          </div>
        </div>
      </div>

      {/* Dataset Actions */}
      <div className="p-3 border-b border-neutral-800/80">
        <button
          onClick={onOpenUploadModal}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 text-xs font-medium rounded-md bg-neutral-200 hover:bg-white text-neutral-900 transition-colors shadow-sm"
        >
          <Plus className="w-4 h-4" />
          <span>Ingest Dataset</span>
        </button>
      </div>

      {/* Dataset Ingestion List */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        <div className="px-3 py-2 text-[11px] font-mono uppercase tracking-wider text-neutral-400 flex items-center justify-between">
          <span>Datasets ({datasets.length})</span>
          {loading && <span className="text-[10px] lowercase text-neutral-400">syncing...</span>}
        </div>

        {datasets.length === 0 ? (
          <div className="p-4 text-center text-xs text-neutral-400 space-y-2">
            <Database className="w-6 h-6 mx-auto text-neutral-400 opacity-60" />
            <p>No datasets ingested yet.</p>
            <p className="text-[11px] text-neutral-400">Upload a CSV or XLSX file to begin.</p>
          </div>
        ) : (
          datasets.map((ds) => {
            const isSelected = selectedDatasetId === ds.dataset_id;
            const isConfirmingDelete = confirmDeleteId === ds.dataset_id;

            return (
              <div
                key={ds.dataset_id}
                onClick={() => onSelectDataset(ds.dataset_id)}
                className={`group relative p-2.5 rounded-md cursor-pointer transition-colors border ${
                  isSelected
                    ? "bg-[#19191b] border-neutral-700/80 text-neutral-100"
                    : "border-transparent hover:bg-[#141415] text-neutral-400 hover:text-neutral-200"
                }`}
              >
                <div className="flex items-start justify-between gap-1.5">
                  <div className="flex items-start gap-2 min-w-0">
                    <FileSpreadsheet className="w-4 h-4 text-neutral-400 mt-0.5 shrink-0" />
                    <div className="min-w-0">
                      <div className="text-xs font-medium truncate" title={ds.original_filename}>
                        {ds.original_filename}
                      </div>
                      <div className="text-[11px] font-mono text-neutral-400 mt-0.5 flex items-center gap-1.5">
                        <span>{ds.row_count.toLocaleString()} rows</span>
                        <span>·</span>
                        <span>{ds.column_count} cols</span>
                        <span>·</span>
                        <span className="uppercase">{ds.file_format}</span>
                      </div>
                    </div>
                  </div>

                  <div className="shrink-0 flex items-center">
                    {isConfirmingDelete ? (
                      <div
                        className="flex items-center gap-1"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          onClick={() => {
                            onDeleteDataset(ds.dataset_id);
                            setConfirmDeleteId(null);
                          }}
                          className="text-[10px] px-1.5 py-0.5 rounded bg-rose-900/60 hover:bg-rose-800 text-rose-200 border border-rose-700/50"
                        >
                          Confirm
                        </button>
                        <button
                          onClick={() => setConfirmDeleteId(null)}
                          className="text-[10px] px-1.5 py-0.5 rounded bg-neutral-800 text-neutral-400"
                        >
                          ✕
                        </button>
                      </div>
                    ) : (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setConfirmDeleteId(ds.dataset_id);
                        }}
                        className="opacity-0 group-hover:opacity-100 p-1 text-neutral-400 hover:text-rose-400 transition-opacity"
                        title="Delete dataset"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Footer System Info */}
      <div className="p-3 border-t border-neutral-800/80 text-[11px] font-mono text-neutral-400 flex items-center justify-between">
        <span>AnalytIQ v1.0</span>
        <span className="text-emerald-500 flex items-center gap-1">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 inline-block"></span>
          Operational
        </span>
      </div>
    </aside>
  );
}
