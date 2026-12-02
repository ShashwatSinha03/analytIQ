"use client";

import React, { useEffect } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("AnalytIQ client boundary caught error:", error);
  }, [error]);

  return (
    <div className="min-h-screen bg-[#070709] text-[#F4F4F6] flex items-center justify-center p-6">
      <div className="max-w-md w-full rounded-2xl cred-card p-6 space-y-4">
        <div className="flex items-center gap-2.5 text-rose-400">
          <AlertTriangle className="w-5 h-5 shrink-0" />
          <h2 className="font-display text-base font-bold">
            Workbench Runtime Exception
          </h2>
        </div>

        <p className="text-xs text-[#A1A1AA] leading-relaxed">
          An unexpected rendering exception occurred while processing the dataset payload. No dataset records were altered.
        </p>

        {error?.message && (
          <div className="p-3 rounded-lg cred-well text-[11px] font-mono text-rose-300 break-words">
            {error.message}
          </div>
        )}

        <button
          type="button"
          onClick={() => reset()}
          className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 text-[#070709] tactile-btn"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          <span>Recover Workspace</span>
        </button>
      </div>
    </div>
  );
}
