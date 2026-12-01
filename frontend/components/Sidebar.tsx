"use client";

import React, { useState } from "react";
import { DatasetMetadata } from "@/types/api";
import {
  Database,
  Plus,
  Trash2,
  FileSpreadsheet,
  Search,
  X,
} from "lucide-react";

interface SidebarProps {
  datasets: DatasetMetadata[];
  selectedDatasetId: string | null;
  onSelectDataset: (id: string) => void;
  onOpenUploadModal: () => void;
  onDeleteDataset: (id: string) => void;
  onOpenCommandPalette: () => void;
  onGoHome?: () => void;
  loading?: boolean;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export function Sidebar({
  datasets,
  selectedDatasetId,
  onSelectDataset,
  onOpenUploadModal,
  onDeleteDataset,
  onOpenCommandPalette,
  onGoHome,
  loading,
  mobileOpen = false,
  onCloseMobile,
}: SidebarProps) {
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
  };

  const sidebarBody = (
    <aside className="w-72 shrink-0 border-r border-white/[0.07] bg-[#0C0C0F] flex flex-col h-full select-none">
      {/* Brand Header */}
      <div className="h-16 px-4 border-b border-white/[0.07] flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => {
            onGoHome?.();
            onCloseMobile?.();
          }}
          className="flex items-center gap-2.5 text-left group rounded-md focus-visible:ring-0"
        >
          <div className="w-8 h-8 rounded-lg bg-gradient-to-b from-white to-neutral-300 text-neutral-950 flex items-center justify-center font-display font-extrabold text-sm shadow-[inset_0_1px_0_#ffffff,0_4px_12px_rgba(255,255,255,0.12)]">
            Q
          </div>
          <div>
            <span className="font-display font-bold text-sm tracking-tight text-[#F4F4F6] group-hover:text-white transition-colors">
              AnalytIQ
            </span>
            <span className="block text-[10px] text-[#71717A] font-mono uppercase tracking-wider">
              Investigation OS
            </span>
          </div>
        </button>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={onOpenCommandPalette}
            aria-label="Open command palette"
            title="Quick jump (Cmd/Ctrl + K)"
            className="hidden sm:inline-flex items-center gap-1.5 px-2 py-1 rounded-md cred-well text-[10px] font-mono text-[#A1A1AA] hover:text-white hover:border-white/15 transition-colors tactile-btn"
          >
            <Search className="w-3 h-3" />
            <span>⌘K</span>
          </button>
          {onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation menu"
              className="lg:hidden p-1.5 rounded-md text-[#A1A1AA] hover:text-white hover:bg-white/5"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      {/* Primary Action */}
      <div className="p-3 border-b border-white/[0.06]">
        <button
          type="button"
          onClick={() => {
            onOpenUploadModal();
            onCloseMobile?.();
          }}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 text-xs font-semibold rounded-lg bg-gradient-to-b from-[#FFFFFF] to-[#E4E4E7] hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff,0_8px_20px_-8px_rgba(255,255,255,0.35)] transition-all tactile-btn"
        >
          <Plus className="w-4 h-4" />
          <span>Ingest Dataset</span>
        </button>
      </div>

      {/* Dataset Vault */}
      <div className="flex-1 overflow-y-auto p-2.5 space-y-1">
        <div className="px-2.5 py-2 text-[10px] font-mono uppercase tracking-[0.08em] text-[#71717A] flex items-center justify-between">
          <span>Dataset Vault ({datasets.length})</span>
          {loading && (
            <span className="text-[10px] lowercase text-[#A1A1AA]">syncing...</span>
          )}
        </div>

        {datasets.length === 0 ? (
          <div className="p-5 text-center text-xs text-[#A1A1AA] space-y-2 cred-well rounded-xl m-1">
            <Database className="w-6 h-6 mx-auto text-[#71717A]" />
            <p className="font-medium text-[#D4D4D8]">No datasets ingested</p>
            <p className="text-[11px] text-[#71717A]">
              Drop a CSV or XLSX file to build an analytical profile.
            </p>
          </div>
        ) : (
          datasets.map((ds) => {
            const isSelected = selectedDatasetId === ds.dataset_id;
            const isConfirmingDelete = confirmDeleteId === ds.dataset_id;

            return (
              <div
                key={ds.dataset_id}
                onClick={() => {
                  onSelectDataset(ds.dataset_id);
                  onCloseMobile?.();
                }}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelectDataset(ds.dataset_id);
                    onCloseMobile?.();
                  }
                }}
                className={`group relative p-2.5 rounded-lg cursor-pointer transition-all border ${
                  isSelected
                    ? "bg-[#18181E] border-white/[0.14] text-[#F4F4F6] shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]"
                    : "border-transparent hover:bg-white/[0.03] text-[#A1A1AA] hover:text-[#F4F4F6]"
                }`}
              >
                {isSelected && (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-2.5 bottom-2.5 w-0.5 rounded-r bg-sky-400"
                  />
                )}

                <div className="flex items-start justify-between gap-1.5 pl-1">
                  <div className="flex items-start gap-2.5 min-w-0">
                    <FileSpreadsheet
                      className={`w-4 h-4 mt-0.5 shrink-0 ${
                        isSelected ? "text-sky-400" : "text-[#71717A]"
                      }`}
                    />
                    <div className="min-w-0">
                      <div
                        className="text-xs font-medium truncate"
                        title={ds.original_filename}
                      >
                        {ds.original_filename}
                      </div>
                      <div className="text-[10px] font-mono text-[#71717A] mt-0.5 flex items-center gap-1.5 tabular-nums">
                        <span>{ds.row_count.toLocaleString()}r</span>
                        <span>·</span>
                        <span>{ds.column_count}c</span>
                        <span>·</span>
                        <span>{formatBytes(ds.file_size_bytes)}</span>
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
                          type="button"
                          onClick={() => {
                            onDeleteDataset(ds.dataset_id);
                            setConfirmDeleteId(null);
                          }}
                          className="text-[10px] px-1.5 py-0.5 rounded bg-rose-950 hover:bg-rose-900 text-rose-200 border border-rose-700/60 tactile-btn"
                        >
                          Confirm
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          aria-label="Cancel delete"
                          className="text-[10px] px-1.5 py-0.5 rounded bg-[#202028] text-[#A1A1AA] hover:text-white"
                        >
                          ✕
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setConfirmDeleteId(ds.dataset_id);
                        }}
                        aria-label={`Delete ${ds.original_filename}`}
                        className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1 rounded text-[#71717A] hover:text-rose-400 transition-opacity"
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

      {/* Footer System Telemetry */}
      <div className="px-4 py-3 border-t border-white/[0.06] text-[10px] font-mono text-[#71717A] flex items-center justify-between">
        <span>DUCKDB + SCIPY CORE</span>
        <span className="text-emerald-400 flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 inline-block animate-pulse motion-reduce:animate-none" />
          READY
        </span>
      </div>
    </aside>
  );

  return (
    <>
      {/* Desktop Rail */}
      <div className="hidden lg:block h-screen shrink-0">{sidebarBody}</div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            onClick={onCloseMobile}
            aria-hidden="true"
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
          />
          <div className="relative z-10 h-full">{sidebarBody}</div>
        </div>
      )}
    </>
  );
}
