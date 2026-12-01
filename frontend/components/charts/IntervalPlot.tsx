"use client";

import React from "react";
import { GroupComparisonMetrics } from "@/types/api";
import { formatCompactNumber } from "@/lib/analytics-helpers";

export function CorrelationGauge({
  coefficient,
  method,
}: {
  coefficient: number;
  method?: string | null;
}) {
  const clamped = Math.max(-1, Math.min(1, coefficient));
  // Map [-1, 1] -> [0%, 100%]
  const pct = ((clamped + 1) / 2) * 100;
  const isCov = method?.toLowerCase() === "covariance";

  if (isCov) return null;

  const strengthLabel =
    Math.abs(clamped) >= 0.7
      ? "Strong"
      : Math.abs(clamped) >= 0.35
      ? "Moderate"
      : "Weak";

  const markerColor =
    clamped >= 0.3 ? "#10B981" : clamped <= -0.3 ? "#FB7185" : "#A1A1AA";

  return (
    <div className="cred-well rounded-lg p-3.5 space-y-2">
      <div className="flex items-center justify-between text-[11px] font-mono">
        <span className="text-[#71717A]">-1.0 Inverse</span>
        <span className="text-[#D4D4D8] font-semibold">
          {strengthLabel} {clamped >= 0 ? "Positive" : "Negative"} ({clamped.toFixed(3)})
        </span>
        <span className="text-[#71717A]">+1.0 Direct</span>
      </div>

      <div className="relative h-2.5 rounded-full bg-gradient-to-r from-rose-500/35 via-neutral-700/40 to-emerald-500/35 overflow-visible">
        <div
          aria-hidden="true"
          className="absolute top-0 bottom-0 left-1/2 w-px bg-white/30"
        />
        <div
          className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-4 h-4 rounded-full border-2 border-[#070709] shadow-md transition-all duration-500 ease-out-expo"
          style={{ left: `${pct}%`, backgroundColor: markerColor }}
        />
      </div>
    </div>
  );
}

interface GroupIntervalPlotProps {
  groups: Record<string, GroupComparisonMetrics>;
  metricColumn: string;
}

export function GroupIntervalPlot({
  groups,
  metricColumn,
}: GroupIntervalPlotProps) {
  const entries = Object.entries(groups).filter(
    ([, m]) => m.mean !== null && m.mean !== undefined
  );
  if (entries.length === 0) return null;

  const lows = entries.map(([, m]) => {
    const mean = m.mean ?? 0;
    const std = m.std ?? 0;
    return m.min !== null && m.min !== undefined ? Math.min(m.min, mean - std) : mean - std;
  });
  const highs = entries.map(([, m]) => {
    const mean = m.mean ?? 0;
    const std = m.std ?? 0;
    return m.max !== null && m.max !== undefined ? Math.max(m.max, mean + std) : mean + std;
  });

  const globalMin = Math.min(...lows);
  const globalMax = Math.max(...highs);
  const span = globalMax - globalMin || 1;

  const scalePct = (val: number) => ((val - globalMin) / span) * 100;

  return (
    <div className="cred-well rounded-lg p-4 space-y-3">
      <div className="flex items-center justify-between text-[11px] font-mono text-[#A1A1AA]">
        <span>Mean ± 1σ Interval &amp; Observed Bounds ({metricColumn})</span>
        <span>
          [{formatCompactNumber(globalMin)} → {formatCompactNumber(globalMax)}]
        </span>
      </div>

      <div className="space-y-2.5">
        {entries.map(([name, m]) => {
          const mean = m.mean ?? 0;
          const std = m.std ?? 0;
          const low = m.min ?? mean - std;
          const high = m.max ?? mean + std;
          const stdLow = Math.max(globalMin, mean - std);
          const stdHigh = Math.min(globalMax, mean + std);

          return (
            <div key={name} className="grid grid-cols-12 items-center gap-3">
              <div
                className="col-span-3 text-[11px] font-mono text-[#D4D4D8] truncate"
                title={name}
              >
                {name}
              </div>
              <div className="col-span-7 relative h-5 flex items-center">
                {/* Full min-max whisker */}
                <div
                  className="absolute h-px bg-white/25"
                  style={{
                    left: `${scalePct(low)}%`,
                    width: `${Math.max(1, scalePct(high) - scalePct(low))}%`,
                  }}
                />
                {/* Mean +/- 1 std bar */}
                <div
                  className="absolute h-2 rounded bg-sky-500/35 border border-sky-400/70"
                  style={{
                    left: `${scalePct(stdLow)}%`,
                    width: `${Math.max(2, scalePct(stdHigh) - scalePct(stdLow))}%`,
                  }}
                />
                {/* Mean dot */}
                <div
                  className="absolute w-2.5 h-2.5 -translate-x-1/2 rounded-full bg-[#F4F4F6] border border-[#070709]"
                  style={{ left: `${scalePct(mean)}%` }}
                  title={`Mean: ${mean.toFixed(2)} ± ${std.toFixed(2)}`}
                />
              </div>
              <div className="col-span-2 text-right text-[11px] font-mono text-[#F4F4F6] tabular-nums">
                {formatCompactNumber(mean)}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
