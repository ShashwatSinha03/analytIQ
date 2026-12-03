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
      <div className="w-8 h-8 rounded-lg bg-gradient-to-b from-white to-neutral-300 text-neutral-950 flex items-center justify-center font-display font-extrabold text-sm shadow-[inset_0_1px_0_#ffffff,0_4px_12px_rgba(255,255,255,0.12)] shrink-0">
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
