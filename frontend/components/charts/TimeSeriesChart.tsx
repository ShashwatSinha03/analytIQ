"use client";

import React, { useState } from "react";
import { formatCompactNumber } from "@/lib/analytics-helpers";

interface TimeSeriesChartProps {
  rows: Record<string, unknown>[];
  xKey: string;
  yKey: string;
  title?: string;
}

interface PlottedPoint {
  label: string;
  value: number;
  x: number;
  y: number;
}

export function TimeSeriesChart({
  rows,
  xKey,
  yKey,
  title,
}: TimeSeriesChartProps) {
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);

  const parsed = rows
    .map((r) => {
      const rawVal = r[yKey];
      const numVal = typeof rawVal === "number" ? rawVal : Number(rawVal);
      return {
        label: String(r[xKey] ?? ""),
        value: Number.isFinite(numVal) ? numVal : 0,
      };
    })
    .filter((d) => d.label !== "");

  if (parsed.length === 0) {
    return null;
  }

  const width = 760;
  const height = 240;
  const pad = { top: 20, right: 20, bottom: 34, left: 56 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const values = parsed.map((d) => d.value);
  const rawMin = Math.min(...values);
  const rawMax = Math.max(...values);
  const minVal = rawMin > 0 ? 0 : rawMin;
  const maxVal = rawMax === minVal ? minVal + 1 : rawMax * 1.08;

  const points: PlottedPoint[] = parsed.map((d, idx) => {
    const x =
      parsed.length === 1
        ? pad.left + plotW / 2
        : pad.left + (idx / (parsed.length - 1)) * plotW;
    const y = pad.top + plotH - ((d.value - minVal) / (maxVal - minVal)) * plotH;
    return { ...d, x, y };
  });

  const linePath = points
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(" ");

  const areaPath =
    points.length > 1
      ? `${linePath} L ${points[points.length - 1].x.toFixed(1)} ${(pad.top + plotH).toFixed(1)} L ${points[0].x.toFixed(1)} ${(pad.top + plotH).toFixed(1)} Z`
      : "";

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => ({
    y: pad.top + plotH * (1 - t),
    label: formatCompactNumber(minVal + (maxVal - minVal) * t),
  }));

  const labelStep = Math.max(1, Math.ceil(points.length / 6));
  const activePoint = hoverIndex !== null ? points[hoverIndex] ?? null : null;

  return (
    <div className="cred-card rounded-xl p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h4 className="font-display text-xs font-semibold text-[#F4F4F6]">
            {title ?? `${yKey} over ${xKey}`}
          </h4>
          <p className="text-[11px] font-mono text-[#71717A]">
            {parsed.length} periods · Hover curve to inspect exact coordinates
          </p>
        </div>
        {activePoint && (
          <div className="px-2.5 py-1 rounded-md cred-well text-[11px] font-mono flex items-center gap-2">
            <span className="text-[#A1A1AA]">{activePoint.label}</span>
            <span className="text-sky-400 font-semibold tabular-nums">
              {activePoint.value.toLocaleString(undefined, { maximumFractionDigits: 2 })}
            </span>
          </div>
        )}
      </div>

      <div className="relative w-full">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto overflow-visible"
          role="img"
          aria-label={`Time series chart of ${yKey} across ${xKey}`}
        >
          <defs>
            <linearGradient id="analytiq-ts-area" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#38BDF8" stopOpacity="0.28" />
              <stop offset="100%" stopColor="#38BDF8" stopOpacity="0.01" />
            </linearGradient>
          </defs>

          {/* Horizontal Gridlines & Y Ticks */}
          {yTicks.map((tick, idx) => (
            <g key={idx}>
              <line
                x1={pad.left}
                y1={tick.y}
                x2={width - pad.right}
                y2={tick.y}
                stroke="rgba(255,255,255,0.06)"
                strokeDasharray="3 3"
              />
              <text
                x={pad.left - 8}
                y={tick.y + 3}
                fill="#71717A"
                fontSize="10"
                fontFamily="monospace"
                textAnchor="end"
              >
                {tick.label}
              </text>
            </g>
          ))}

          {/* X Axis Labels */}
          {points.map((pt, idx) => {
            if (idx % labelStep !== 0 && idx !== points.length - 1) return null;
            return (
              <text
                key={`${pt.label}-${idx}`}
                x={pt.x}
                y={height - 8}
                fill="#71717A"
                fontSize="10"
                fontFamily="monospace"
                textAnchor="middle"
              >
                {pt.label.length > 12 ? pt.label.slice(0, 12) : pt.label}
              </text>
            );
          })}

          {/* Area Fill & Stroke */}
          {areaPath && <path d={areaPath} fill="url(#analytiq-ts-area)" />}
          <path
            d={linePath}
            fill="none"
            stroke="#38BDF8"
            strokeWidth={2}
            strokeLinejoin="round"
            strokeLinecap="round"
          />

          {/* Crosshair */}
          {activePoint && (
            <line
              x1={activePoint.x}
              y1={pad.top}
              x2={activePoint.x}
              y2={pad.top + plotH}
              stroke="rgba(255,255,255,0.22)"
              strokeDasharray="3 3"
            />
          )}

          {/* Data Points & Wide Hover Targets */}
          {points.map((pt, idx) => {
            const isHovered = hoverIndex === idx;
            return (
              <g
                key={`${pt.label}-pt-${idx}`}
                onMouseEnter={() => setHoverIndex(idx)}
                onMouseLeave={() => setHoverIndex(null)}
                className="cursor-crosshair"
              >
                <rect
                  x={pt.x - Math.max(8, plotW / (points.length * 2))}
                  y={pad.top}
                  width={Math.max(16, plotW / points.length)}
                  height={plotH}
                  fill="transparent"
                />
                <circle
                  cx={pt.x}
                  cy={pt.y}
                  r={isHovered ? 5 : points.length <= 24 ? 3 : 0}
                  fill={isHovered ? "#F4F4F6" : "#38BDF8"}
                  stroke="#070709"
                  strokeWidth={1.5}
                />
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
