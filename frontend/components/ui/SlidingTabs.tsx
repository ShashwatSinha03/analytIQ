"use client";

import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

export interface TabOption<T extends string = string> {
  id: T;
  label: string;
  icon?: React.ReactNode;
  accent?: boolean;
  badge?: string | number;
}

interface SlidingTabsProps<T extends string = string> {
  tabs: TabOption<T>[];
  activeTab: T;
  onChange: (id: T) => void;
  ariaLabel?: string;
  className?: string;
  size?: "sm" | "md";
}

export function SlidingTabs<T extends string = string>({
  tabs,
  activeTab,
  onChange,
  ariaLabel = "Workspace navigation",
  className = "",
  size = "md",
}: SlidingTabsProps<T>) {
  const containerRef = useRef<HTMLDivElement>(null);
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const [indicator, setIndicator] = useState<{
    left: number;
    width: number;
    ready: boolean;
  }>({ left: 0, width: 0, ready: false });

  const measureIndicator = useCallback(() => {
    const container = containerRef.current;
    const activeEl = tabRefs.current[activeTab];
    if (!container || !activeEl) return;

    const containerRect = container.getBoundingClientRect();
    const activeRect = activeEl.getBoundingClientRect();
    setIndicator({
      left: activeRect.left - containerRect.left + container.scrollLeft,
      width: activeRect.width,
      ready: true,
    });
  }, [activeTab]);

  useLayoutEffect(() => {
    measureIndicator();
  }, [measureIndicator, tabs]);

  useEffect(() => {
    window.addEventListener("resize", measureIndicator);
    return () => window.removeEventListener("resize", measureIndicator);
  }, [measureIndicator]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    if (e.key === "ArrowRight") {
      e.preventDefault();
      const next = tabs[(idx + 1) % tabs.length];
      if (next) {
        onChange(next.id);
        tabRefs.current[next.id]?.focus();
      }
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      const prev = tabs[(idx - 1 + tabs.length) % tabs.length];
      if (prev) {
        onChange(prev.id);
        tabRefs.current[prev.id]?.focus();
      }
    }
  };

  const activeOption = tabs.find((t) => t.id === activeTab);
  const padClass = size === "sm" ? "px-2.5 py-1 text-[11px]" : "px-3 py-1.5 text-xs";

  return (
    <div
      ref={containerRef}
      role="tablist"
      aria-label={ariaLabel}
      className={`relative inline-flex items-center gap-0.5 rounded-lg p-1 cred-well overflow-x-auto max-w-full ${className}`}
    >
      {indicator.ready && (
        <div
          aria-hidden="true"
          className={`absolute top-1 bottom-1 rounded-md pointer-events-none transition-[transform,width] duration-300 ease-spring-snappy ${
            activeOption?.accent
              ? "bg-gradient-to-b from-white to-[#d4d4dc] border border-white/60 shadow-[inset_0_1px_0_#ffffff,0_3px_10px_rgba(255,255,255,0.22),0_2px_4px_rgba(0,0,0,0.65)]"
              : "bg-gradient-to-b from-[#2b2b36] to-[#1d1d24] border border-white/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.16),inset_0_-1px_0_rgba(0,0,0,0.5),0_2px_6px_rgba(0,0,0,0.75)]"
          }`}
          style={{
            width: `${indicator.width}px`,
            transform: `translateX(${indicator.left - 4}px)`,
          }}
        />
      )}

      {tabs.map((tab, idx) => {
        const isActive = tab.id === activeTab;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              tabRefs.current[tab.id] = el;
            }}
            type="button"
            role="tab"
            aria-selected={isActive}
            tabIndex={isActive ? 0 : -1}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className={`relative z-10 inline-flex items-center gap-1.5 rounded-md font-medium whitespace-nowrap transition-colors duration-200 tactile-btn ${padClass} ${
              isActive
                ? tab.accent
                  ? "text-neutral-950 font-semibold"
                  : "text-[#F4F4F6]"
                : "text-[#A1A1AA] hover:text-[#F4F4F6]"
            }`}
          >
            {tab.icon && <span className="shrink-0">{tab.icon}</span>}
            <span>{tab.label}</span>
            {tab.badge !== undefined && (
              <span
                className={`text-[10px] font-mono px-1.5 py-0.2 rounded tabular-nums ${
                  isActive
                    ? tab.accent
                      ? "bg-neutral-900/15 text-neutral-900"
                      : "bg-white/10 text-neutral-200"
                    : "bg-white/5 text-neutral-400"
                }`}
              >
                {tab.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
