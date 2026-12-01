"use client";

import React, { useState } from "react";
import { formatCompactNumber } from "@/lib/analytics-helpers";

interface CategoryBarChartProps {
  rows: Record<string, unknown>[];
  labelKey: string;
  valueKey: string;
  title?: string;
  maxBars?: number;
}

export function CategoryBarChart({
  rows,
  labelKey,
  valueKey,
  title,
  maxBars = 14,
}: CategoryBarChartProps) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  const items = rows
    .slice(0, maxBars)
    .map((r) => {
      const raw = r[valueKey];
      const num = typeof raw === "number" ? raw : Number(raw);
      return {
        label:
          r[labelKey] === null || r[labelKey] === undefined
            ? "<null>"
            : String(r[labelKey]),
        value: Number.isFinite(num) ? num : 0,
      };
    });

  if (items.length === 0) return null;

  const maxAbs = Math.max(1e-9, ...items.map((i) => Math.abs(i.value)));

  return (
    <div className="cred-card rounded-xl p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h4 className="font-display text-xs font-semibold text-[#F4F4F6]">
            {title ?? `${valueKey} by ${labelKey}`}
          </h4>
          <p className="text-[11px] font-mono text-[#71717A]">
            Showing {items.length} of {rows.length} groups
          </p>
        </div>
        <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-white/5 text-[#A1A1AA] border border-white/[0.07]">
          {valueKey}
        </span>
      </div>

      <div className="space-y-2">
        {items.map((item, idx) => {
          const pct = Math.max(2, (Math.abs(item.value) / maxAbs) * 100);
          const isNegative = item.value < 0;
          const isHovered = hoveredIdx === idx;
          return (
            <div
              key={`${item.label}-${idx}`}
              onMouseEnter={() => setHoveredIdx(idx)}
              onMouseLeave={() => setHoveredIdx(null)}
              className={`grid grid-cols-12 items-center gap-3 px-2 py-1.5 rounded-lg transition-colors ${
                isHovered ? "bg-white/[0.04]" : ""
              }`}
            >
              <div
                className="col-span-4 sm:col-span-3 text-[11px] font-mono text-[#D4D4D8] truncate"
                title={item.label}
              >
                {item.label}
              </div>

              <div className="col-span-6 sm:col-span-7 h-2.5 rounded-full cred-well overflow-hidden flex items-center">
                <div
                  className={`h-full rounded-full transition-all duration-500 ease-out-expo ${
                    isNegative
                      ? "bg-gradient-to-r from-rose-500/80 to-rose-400"
                      : isHovered
                      ? "bg-gradient-to-r from-sky-400 to-emerald-400"
                      : "bg-gradient-to-r from-sky-500/80 to-sky-400"
                  }`}
                  style={{ width: `${pct}%` }}
                />
              </div>

              <div className="col-span-2 text-right text-[11px] font-mono text-[#F4F4F6] tabular-nums">
                {formatCompactNumber(item.value)}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
