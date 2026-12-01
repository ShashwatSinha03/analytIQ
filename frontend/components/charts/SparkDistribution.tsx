"use client";

import React from "react";
import { CategoricalValueFrequency, NumericSummary } from "@/types/api";

interface HygieneRingProps {
  score: number;
  size?: number;
}

export function HygieneRing({ score, size = 44 }: HygieneRingProps) {
  const clamped = Math.max(0, Math.min(100, score));
  const strokeWidth = 4;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;

  const strokeColor =
    clamped >= 90 ? "#10B981" : clamped >= 75 ? "#F59E0B" : "#FB7185";

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      role="img"
      aria-label={`Data hygiene score ${clamped} out of 100`}
      className="shrink-0 -rotate-90"
    >
      <circle
        cx={size / 2}
        cy={size / 2}
        r={radius}
        fill="none"
        stroke="rgba(255,255,255,0.08)"
        strokeWidth={strokeWidth}
      />
      <circle
        cx={size / 2}
        cy={size / 2}
        r={radius}
        fill="none"
        stroke={strokeColor}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeDasharray={circumference}
        strokeDashoffset={dashOffset}
        className="transition-[stroke-dashoffset] duration-700 ease-out-expo"
      />
    </svg>
  );
}

interface NumericWhiskerGlyphProps {
  summary: NumericSummary;
  compact?: boolean;
}

export function NumericWhiskerGlyph({
  summary,
  compact = true,
}: NumericWhiskerGlyphProps) {
  const { min, q25, median, q75, max } = summary;
  if (
    min === null ||
    max === null ||
    q25 === null ||
    q75 === null ||
    median === null
  ) {
    return <span className="text-[11px] font-mono text-[#71717A]">—</span>;
  }

  const width = compact ? 136 : 360;
  const height = compact ? 20 : 48;
  const padX = compact ? 6 : 14;
  const trackW = width - padX * 2;
  const span = max - min;

  const scaleX = (val: number): number => {
    if (span <= 0 || !Number.isFinite(span)) return padX + trackW / 2;
    return padX + ((val - min) / span) * trackW;
  };

  const xMin = scaleX(min);
  const xQ1 = scaleX(q25);
  const xMed = scaleX(median);
  const xQ3 = scaleX(q75);
  const xMax = scaleX(max);
  const cy = compact ? height / 2 : 18;
  const boxH = compact ? 8 : 14;

  return (
    <div className={compact ? "inline-flex items-center gap-2" : "w-full space-y-2"}>
      <svg
        width={compact ? width : "100%"}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        className="overflow-visible"
        role="img"
        aria-label={`Range ${min.toFixed(2)} to ${max.toFixed(2)}, median ${median.toFixed(2)}`}
      >
        {/* Whisker line */}
        <line
          x1={xMin}
          y1={cy}
          x2={xMax}
          y2={cy}
          stroke="rgba(255,255,255,0.22)"
          strokeWidth={1.5}
        />
        {/* Min/Max end caps */}
        <line
          x1={xMin}
          y1={cy - boxH / 2}
          x2={xMin}
          y2={cy + boxH / 2}
          stroke="rgba(255,255,255,0.35)"
          strokeWidth={1.5}
        />
        <line
          x1={xMax}
          y1={cy - boxH / 2}
          x2={xMax}
          y2={cy + boxH / 2}
          stroke="rgba(255,255,255,0.35)"
          strokeWidth={1.5}
        />
        {/* IQR Box */}
        <rect
          x={Math.min(xQ1, xQ3)}
          y={cy - boxH / 2}
          width={Math.max(3, Math.abs(xQ3 - xQ1))}
          height={boxH}
          rx={2}
          fill="rgba(56, 189, 248, 0.25)"
          stroke="#38BDF8"
          strokeWidth={1.2}
        />
        {/* Median tick */}
        <line
          x1={xMed}
          y1={cy - boxH / 2 - 2}
          x2={xMed}
          y2={cy + boxH / 2 + 2}
          stroke="#F4F4F6"
          strokeWidth={2}
        />
        {!compact && (
          <>
            <text
              x={xMin}
              y={height - 4}
              fill="#71717A"
              fontSize="9"
              fontFamily="monospace"
              textAnchor="start"
            >
              {min.toFixed(1)}
            </text>
            <text
              x={xMed}
              y={height - 4}
              fill="#F4F4F6"
              fontSize="9"
              fontFamily="monospace"
              textAnchor="middle"
            >
              med {median.toFixed(1)}
            </text>
            <text
              x={xMax}
              y={height - 4}
              fill="#71717A"
              fontSize="9"
              fontFamily="monospace"
              textAnchor="end"
            >
              {max.toFixed(1)}
            </text>
          </>
        )}
      </svg>
      {compact && (
        <span className="text-[10px] font-mono text-[#A1A1AA] tabular-nums whitespace-nowrap">
          μ {summary.mean !== null ? summary.mean.toFixed(1) : "—"}
        </span>
      )}
    </div>
  );
}

interface CategoricalShareBarProps {
  topValues: CategoricalValueFrequency[];
}

const SEGMENT_COLORS = ["#10B981", "#38BDF8", "#818CF8", "#52525B"];

export function CategoricalShareBar({ topValues }: CategoricalShareBarProps) {
  if (!topValues || topValues.length === 0) {
    return <span className="text-[11px] font-mono text-[#71717A]">—</span>;
  }

  const top3 = topValues.slice(0, 3);
  const covered = top3.reduce((sum, item) => sum + item.percentage, 0);
  const remainder = Math.max(0, 100 - covered);

  return (
    <div className="space-y-1 max-w-[200px]">
      <div className="h-1.5 w-full rounded-full bg-white/[0.06] overflow-hidden flex">
        {top3.map((tv, idx) => (
          <div
            key={`${tv.value}-${idx}`}
            style={{
              width: `${Math.max(2, tv.percentage)}%`,
              backgroundColor: SEGMENT_COLORS[idx] ?? "#52525B",
            }}
            title={`${tv.value || "<empty>"}: ${tv.percentage.toFixed(1)}%`}
          />
        ))}
        {remainder > 1 && (
          <div
            style={{ width: `${remainder}%`, backgroundColor: "#27272A" }}
            title={`Other values: ${remainder.toFixed(1)}%`}
          />
        )}
      </div>
      <div className="text-[10px] font-mono text-[#A1A1AA] truncate">
        {top3[0]?.value || "<empty>"} ({top3[0]?.percentage.toFixed(0)}%)
        {top3.length > 1 ? ` · +${top3.length - 1}` : ""}
      </div>
    </div>
  );
}

interface TypeSegment {
  label: string;
  count: number;
  color: string;
}

export function ColumnCompositionBar({ segments }: { segments: TypeSegment[] }) {
  const total = segments.reduce((sum, s) => sum + s.count, 0);
  if (total === 0) return null;

  return (
    <div className="space-y-1.5">
      <div className="h-1.5 w-full rounded-full bg-white/[0.06] overflow-hidden flex gap-0.5">
        {segments
          .filter((s) => s.count > 0)
          .map((seg) => (
            <div
              key={seg.label}
              style={{
                width: `${(seg.count / total) * 100}%`,
                backgroundColor: seg.color,
              }}
              title={`${seg.label}: ${seg.count}`}
            />
          ))}
      </div>
      <div className="flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[10px] font-mono text-[#A1A1AA]">
        {segments
          .filter((s) => s.count > 0)
          .map((seg) => (
            <span key={seg.label} className="inline-flex items-center gap-1">
              <span
                className="w-1.5 h-1.5 rounded-full"
                style={{ backgroundColor: seg.color }}
              />
              {seg.count} {seg.label}
            </span>
          ))}
      </div>
    </div>
  );
}
