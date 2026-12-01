import React from "react";

export function OverviewSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading dataset profile">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="cred-card rounded-xl p-5 space-y-3">
            <div className="h-3 w-24 rounded skeleton-shimmer" />
            <div className="h-7 w-28 rounded skeleton-shimmer" />
            <div className="h-2.5 w-36 rounded skeleton-shimmer" />
          </div>
        ))}
      </div>

      <div className="cred-surface rounded-xl overflow-hidden">
        <div className="p-4 border-b border-white/[0.06] flex items-center justify-between">
          <div className="space-y-2">
            <div className="h-4 w-44 rounded skeleton-shimmer" />
            <div className="h-3 w-64 rounded skeleton-shimmer" />
          </div>
          <div className="h-8 w-56 rounded-lg skeleton-shimmer" />
        </div>
        <div className="divide-y divide-white/[0.05]">
          {[0, 1, 2, 3, 4, 5].map((r) => (
            <div key={r} className="px-4 py-3 flex items-center gap-4">
              <div className="h-3.5 w-32 rounded skeleton-shimmer" />
              <div className="h-5 w-20 rounded-md skeleton-shimmer" />
              <div className="h-3 w-24 rounded skeleton-shimmer" />
              <div className="h-3 w-16 rounded skeleton-shimmer" />
              <div className="h-4 flex-1 rounded skeleton-shimmer" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function DataGridSkeleton({ cols = 6, rows = 8 }: { cols?: number; rows?: number }) {
  return (
    <div className="divide-y divide-white/[0.05]" aria-busy="true" aria-label="Loading records">
      {Array.from({ length: rows }).map((_, rIdx) => (
        <div key={rIdx} className="flex items-center gap-3 px-4 py-2.5">
          <div className="h-3 w-8 rounded skeleton-shimmer shrink-0" />
          {Array.from({ length: cols }).map((__, cIdx) => (
            <div
              key={cIdx}
              className="h-3 flex-1 rounded skeleton-shimmer"
              style={{ opacity: 1 - rIdx * 0.06 }}
            />
          ))}
        </div>
      ))}
    </div>
  );
}

export function ChartSkeleton() {
  return (
    <div className="cred-card rounded-xl p-5 space-y-4" aria-busy="true" aria-label="Loading visualization">
      <div className="flex items-center justify-between">
        <div className="h-4 w-40 rounded skeleton-shimmer" />
        <div className="h-3 w-24 rounded skeleton-shimmer" />
      </div>
      <div className="h-52 w-full rounded-lg skeleton-shimmer" />
    </div>
  );
}
