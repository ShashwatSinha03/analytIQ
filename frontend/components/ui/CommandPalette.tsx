"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { DatasetMetadata, ColumnProfile } from "@/types/api";
import {
  Search,
  Database,
  UploadCloud,
  LayoutGrid,
  Table2,
  BarChart3,
  Cpu,
  BrainCircuit,
  Hash,
  Type,
  Calendar,
  CornerDownLeft,
} from "lucide-react";

export type CommandTab = "overview" | "explorer" | "analytics" | "ml" | "investigation";

interface CommandItem {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon: React.ReactNode;
  onSelect: () => void;
}

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  datasets: DatasetMetadata[];
  activeDatasetId: string | null;
  activeColumns: ColumnProfile[];
  onSelectDataset: (id: string) => void;
  onSelectTab: (tab: CommandTab) => void;
  onOpenUpload: () => void;
  onInspectColumn?: (columnName: string) => void;
}

export function CommandPalette({
  isOpen,
  onClose,
  datasets,
  activeDatasetId,
  activeColumns,
  onSelectDataset,
  onSelectTab,
  onOpenUpload,
  onInspectColumn,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isOpen) {
      setQuery("");
      setActiveIndex(0);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [isOpen]);

  const items = useMemo<CommandItem[]>(() => {
    const list: CommandItem[] = [];

    list.push({
      id: "action-upload",
      group: "Quick Actions",
      label: "Ingest New CSV or XLSX Dataset",
      hint: "Upload",
      icon: <UploadCloud className="w-4 h-4 text-emerald-400" />,
      onSelect: () => {
        onOpenUpload();
        onClose();
      },
    });

    if (activeDatasetId) {
      const tabActions: { id: CommandTab; label: string; icon: React.ReactNode }[] = [
        { id: "overview", label: "Jump to Dataset Overview", icon: <LayoutGrid className="w-4 h-4 text-neutral-300" /> },
        { id: "explorer", label: "Jump to Raw Data Explorer", icon: <Table2 className="w-4 h-4 text-sky-400" /> },
        { id: "analytics", label: "Jump to Deterministic Analytics", icon: <BarChart3 className="w-4 h-4 text-blue-400" /> },
        { id: "ml", label: "Jump to ML Studio (Anomalies & Clusters)", icon: <Cpu className="w-4 h-4 text-purple-400" /> },
        { id: "investigation", label: "Jump to AI Root-Cause Investigation", icon: <BrainCircuit className="w-4 h-4 text-indigo-400" /> },
      ];
      for (const tab of tabActions) {
        list.push({
          id: `tab-${tab.id}`,
          group: "Workspace Navigation",
          label: tab.label,
          hint: "Tab",
          icon: tab.icon,
          onSelect: () => {
            onSelectTab(tab.id);
            onClose();
          },
        });
      }
    }

    for (const ds of datasets) {
      list.push({
        id: `ds-${ds.dataset_id}`,
        group: "Datasets",
        label: ds.original_filename,
        hint: `${ds.row_count.toLocaleString()} rows · ${ds.file_format.toUpperCase()}`,
        icon: <Database className="w-4 h-4 text-neutral-400" />,
        onSelect: () => {
          onSelectDataset(ds.dataset_id);
          onClose();
        },
      });
    }

    if (activeDatasetId && onInspectColumn) {
      for (const col of activeColumns) {
        const icon =
          col.inferred_type === "numeric" ? (
            <Hash className="w-4 h-4 text-sky-400" />
          ) : col.inferred_type === "datetime" ? (
            <Calendar className="w-4 h-4 text-amber-400" />
          ) : (
            <Type className="w-4 h-4 text-emerald-400" />
          );
        list.push({
          id: `col-${col.name}`,
          group: "Active Dataset Columns",
          label: `Inspect column: ${col.name}`,
          hint: `${col.inferred_type} · ${col.unique_count.toLocaleString()} unique`,
          icon,
          onSelect: () => {
            onSelectTab("overview");
            onInspectColumn(col.name);
            onClose();
          },
        });
      }
    }

    return list;
  }, [
    activeColumns,
    activeDatasetId,
    datasets,
    onClose,
    onInspectColumn,
    onOpenUpload,
    onSelectDataset,
    onSelectTab,
  ]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items.slice(0, 14);
    return items
      .filter(
        (item) =>
          item.label.toLowerCase().includes(q) ||
          item.group.toLowerCase().includes(q) ||
          (item.hint && item.hint.toLowerCase().includes(q))
      )
      .slice(0, 14);
  }, [items, query]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        setActiveIndex((prev) => (filtered.length > 0 ? (prev + 1) % filtered.length : 0));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setActiveIndex((prev) =>
          filtered.length > 0 ? (prev - 1 + filtered.length) % filtered.length : 0
        );
      } else if (e.key === "Enter" && filtered[activeIndex]) {
        e.preventDefault();
        filtered[activeIndex].onSelect();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [activeIndex, filtered, isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-[14vh] px-4"
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
    >
      <div
        onClick={onClose}
        aria-hidden="true"
        className="fixed inset-0 bg-black/70 backdrop-blur-sm"
      />

      <div className="relative z-10 w-full max-w-xl rounded-2xl bg-[#121217] border border-white/15 shadow-[0_24px_80px_rgba(0,0,0,0.9)] overflow-hidden animate-fade-up">
        <div className="flex items-center gap-3 px-4 py-3.5 border-b border-white/[0.08]">
          <Search className="w-4 h-4 text-[#A1A1AA] shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to dataset, workspace tab, column, or upload..."
            className="flex-1 bg-transparent text-sm text-[#F4F4F6] placeholder-[#71717A] focus:outline-none focus:shadow-none"
          />
          <kbd className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/5 border border-white/10 text-[#A1A1AA]">
            ESC
          </kbd>
        </div>

        <div className="max-h-80 overflow-y-auto py-2">
          {filtered.length === 0 ? (
            <div className="px-4 py-8 text-center text-xs text-[#A1A1AA]">
              No matching commands or schema entries for &ldquo;{query}&rdquo;.
            </div>
          ) : (
            filtered.map((item, idx) => {
              const isHighlighted = idx === activeIndex;
              return (
                <button
                  key={item.id}
                  type="button"
                  onMouseEnter={() => setActiveIndex(idx)}
                  onClick={item.onSelect}
                  className={`w-full px-4 py-2.5 flex items-center justify-between gap-3 text-left transition-colors ${
                    isHighlighted ? "bg-white/[0.07]" : "hover:bg-white/[0.04]"
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <span className="shrink-0">{item.icon}</span>
                    <div className="min-w-0">
                      <div className="text-xs font-medium text-[#F4F4F6] truncate">
                        {item.label}
                      </div>
                      <div className="text-[10px] font-mono text-[#71717A]">
                        {item.group}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {item.hint && (
                      <span className="text-[11px] font-mono text-[#A1A1AA]">
                        {item.hint}
                      </span>
                    )}
                    {isHighlighted && (
                      <CornerDownLeft className="w-3.5 h-3.5 text-[#A1A1AA]" />
                    )}
                  </div>
                </button>
              );
            })
          )}
        </div>

        <div className="px-4 py-2 border-t border-white/[0.06] bg-[#0C0C0F] flex items-center justify-between text-[10px] font-mono text-[#71717A]">
          <span>Navigate with ↑↓ · Execute with Enter</span>
          <span>AnalytIQ Command Bar</span>
        </div>
      </div>
    </div>
  );
}
