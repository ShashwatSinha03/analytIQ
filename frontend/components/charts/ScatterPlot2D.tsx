"use client";

import React, { useMemo, useState } from "react";
import { formatCompactNumber } from "@/lib/analytics-helpers";

export interface ScatterPoint {
  id: string;
  x: number;
  y: number;
  label: string;
  groupId?: number;
  isNoise?: boolean;
  isHighlight?: boolean;
  detailText?: string;
}

interface ScatterPlot2DProps {
  points: ScatterPoint[];
  xLabel: string;
  yLabel: string;
  title: string;
  subtitle?: string;
  onSelectPoint?: (point: ScatterPoint) => void;
}

const CLUSTER_PALETTE = [
  "#38BDF8",
  "#10B981",
  "#818CF8",
  "#F59E0B",
  "#FB7185",
  "#2DD4BF",
  "#A78BFA",
  "#F472B6",
];

export function ScatterPlot2D({
  points,
  xLabel,
  yLabel,
  title,
  subtitle,
  onSelectPoint,
}: ScatterPlot2DProps) {
  const [hovered, setHovered] = useState<ScatterPoint | null>(null);

  const bounds = useMemo(() => {
    const valid = points.filter(
      (p) => Number.isFinite(p.x) && Number.isFinite(p.y)
    );
    if (valid.length === 0) return null;
    const xs = valid.map((p) => p.x);
    const ys = valid.map((p) => p.y);
    const xMin = Math.min(...xs);
    const xMax = Math.max(...xs);
    const yMin = Math.min(...ys);
    const yMax = Math.max(...ys);
    return {
      valid,
      xMin,
      xMax: xMax === xMin ? xMin + 1 : xMax,
      yMin,
      yMax: yMax === yMin ? yMin + 1 : yMax,
    };
  }, [points]);

  if (!bounds) {
    return null;
  }

  const width = 720;
  const height = 270;
  const pad = { top: 20, right: 24, bottom: 38, left: 58 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const toX = (val: number) =>
    pad.left + ((val - bounds.xMin) / (bounds.xMax - bounds.xMin)) * plotW;
  const toY = (val: number) =>
    pad.top + plotH - ((val - bounds.yMin) / (bounds.yMax - bounds.yMin)) * plotH;

  return (
    <div className="cred-card rounded-xl p-4 space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h4 className="font-display text-xs font-semibold text-[#F4F4F6]">
            {title}
          </h4>
          {subtitle && (
            <p className="text-[11px] font-mono text-[#71717A]">{subtitle}</p>
          )}
        </div>

        {hovered ? (
          <div className="px-2.5 py-1 rounded-md cred-well text-[11px] font-mono flex items-center gap-2">
            <span className="text-[#F4F4F6] font-semibold">{hovered.label}</span>
            <span className="text-[#A1A1AA] tabular-nums">
              ({formatCompactNumber(hovered.x)}, {formatCompactNumber(hovered.y)})
            </span>
            {hovered.detailText && (
              <span className="text-sky-400">{hovered.detailText}</span>
            )}
          </div>
        ) : (
          <span className="text-[10px] font-mono text-[#71717A]">
            {bounds.valid.length} plotted observations
          </span>
        )}
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto overflow-visible"
        role="img"
        aria-label={title}
      >
        {/* Subtle Grid */}
        {[0, 0.25, 0.5, 0.75, 1].map((t, idx) => {
          const y = pad.top + plotH * (1 - t);
          const val = bounds.yMin + (bounds.yMax - bounds.yMin) * t;
          return (
            <g key={`y-${idx}`}>
              <line
                x1={pad.left}
                y1={y}
                x2={width - pad.right}
                y2={y}
                stroke="rgba(255,255,255,0.06)"
                strokeDasharray="3 3"
              />
              <text
                x={pad.left - 8}
                y={y + 3}
                fill="#71717A"
                fontSize="10"
                fontFamily="monospace"
                textAnchor="end"
              >
                {formatCompactNumber(val)}
              </text>
            </g>
          );
        })}

        {[0, 0.5, 1].map((t, idx) => {
          const x = pad.left + plotW * t;
          const val = bounds.xMin + (bounds.xMax - bounds.xMin) * t;
          return (
            <text
              key={`x-${idx}`}
              x={x}
              y={height - 16}
              fill="#71717A"
              fontSize="10"
              fontFamily="monospace"
              textAnchor={t === 0 ? "start" : t === 1 ? "end" : "middle"}
            >
              {formatCompactNumber(val)}
            </text>
          );
        })}

        {/* Axis Labels */}
        <text
          x={pad.left + plotW / 2}
          y={height - 2}
          fill="#A1A1AA"
          fontSize="10"
          fontFamily="monospace"
          textAnchor="middle"
        >
          {xLabel}
        </text>
        <text
          x={14}
          y={pad.top + plotH / 2}
          fill="#A1A1AA"
          fontSize="10"
          fontFamily="monospace"
          textAnchor="middle"
          transform={`rotate(-90 14 ${pad.top + plotH / 2})`}
        >
          {yLabel}
        </text>

        {/* Points */}
        {bounds.valid.map((pt) => {
          const cx = toX(pt.x);
          const cy = toY(pt.y);
          const isHov = hovered?.id === pt.id;
          const color = pt.isNoise
            ? "#71717A"
            : pt.isHighlight
            ? "#FB7185"
            : pt.groupId !== undefined
            ? CLUSTER_PALETTE[Math.abs(pt.groupId) % CLUSTER_PALETTE.length]
            : "#38BDF8";

          return (
            <g
              key={pt.id}
              onMouseEnter={() => setHovered(pt)}
              onMouseLeave={() => setHovered(null)}
              onClick={() => onSelectPoint?.(pt)}
              className={onSelectPoint ? "cursor-pointer" : "cursor-crosshair"}
            >
              {pt.isHighlight && (
                <circle
                  cx={cx}
                  cy={cy}
                  r={isHov ? 11 : 8}
                  fill="rgba(251, 113, 133, 0.16)"
                />
              )}
              <circle
                cx={cx}
                cy={cy}
                r={isHov ? 6 : pt.isHighlight ? 4.5 : 3.5}
                fill={color}
                fillOpacity={pt.isNoise ? 0.5 : 0.88}
                stroke="#070709"
                strokeWidth={1.2}
              />
            </g>
          );
        })}
      </svg>
    </div>
  );
}
