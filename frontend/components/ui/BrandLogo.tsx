"use client";

import React from "react";

interface BrandLogoProps {
  onClick?: () => void;
  subtitle?: string;
  showWordmark?: boolean;
}

export function BrandLogo({
  onClick,
  subtitle,
  showWordmark = true,
}: BrandLogoProps) {
  const content = (
    <div className="flex items-center gap-2.5 text-left group">
      <div className="w-8 h-8 rounded-lg bg-gradient-to-b from-white via-[#eceef2] to-[#c9cdd6] text-neutral-950 border border-white/50 flex items-center justify-center font-display font-extrabold text-sm shadow-[inset_0_1px_1px_#ffffff,inset_0_-2px_2px_rgba(0,0,0,0.18),0_4px_12px_rgba(0,0,0,0.7),0_0_0_1px_rgba(0,0,0,0.6)] group-active:translate-y-px transition-transform shrink-0">
        Q
      </div>
      {showWordmark && (
        <div className="min-w-0">
          <span className="font-display font-bold text-sm tracking-tight text-[#F4F4F6] group-hover:text-white transition-colors block truncate">
            AnalytIQ
          </span>
          {subtitle && (
            <span className="block text-[10px] text-[#71717A] font-mono uppercase tracking-wider truncate">
              {subtitle}
            </span>
          )}
        </div>
      )}
    </div>
  );

  if (!onClick) {
    return content;
  }

  return (
    <button
      type="button"
      onClick={onClick}
      aria-label="AnalytIQ Home"
      className="rounded-md focus-visible:ring-0 shrink-0"
    >
      {content}
    </button>
  );
}
