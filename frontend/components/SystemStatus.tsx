"use client";

import React from "react";
import { useHealthCheck } from "@/hooks/useHealthCheck";
import { API_BASE_URL } from "@/lib/api";
import { CheckCircle2, AlertCircle, RefreshCw, Server } from "lucide-react";

export function SystemStatus() {
  const { data, loading, error, refetch } = useHealthCheck();

  return (
    <div className="rounded-xl border border-neutral-800 bg-neutral-900/60 p-6 backdrop-blur-sm">
      <div className="flex items-center justify-between pb-4 border-b border-neutral-800">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-neutral-800 text-neutral-300">
            <Server className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-sm font-medium text-neutral-200">Backend Core Service</h3>
            <p className="text-xs text-neutral-500 font-mono">{API_BASE_URL}</p>
          </div>
        </div>

        <button
          onClick={() => refetch()}
          disabled={loading}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-neutral-300 bg-neutral-800 hover:bg-neutral-700 disabled:opacity-50 rounded-md transition-colors"
          title="Recheck service status"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          {loading ? "Checking..." : "Refresh"}
        </button>
      </div>

      <div className="mt-4">
        {loading && !data && (
          <div className="flex items-center gap-2 text-sm text-neutral-400 py-2">
            <div className="w-2 h-2 rounded-full bg-amber-400 animate-ping" />
            <span>Establishing connection to backend API...</span>
          </div>
        )}

        {error && (
          <div className="flex items-start gap-3 rounded-lg border border-red-950/60 bg-red-950/20 p-4 text-sm text-red-300">
            <AlertCircle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
            <div>
              <p className="font-medium text-red-200">Connection Failed</p>
              <p className="text-xs text-red-400/90 mt-1">{error}</p>
              <p className="text-xs text-neutral-500 mt-2">
                Ensure backend service is running on <code className="font-mono text-neutral-400">{API_BASE_URL}</code>
              </p>
            </div>
          </div>
        )}

        {data && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-sm text-emerald-400">
              <CheckCircle2 className="w-5 h-5 text-emerald-400" />
              <span className="font-medium">System Operational</span>
              <span className="text-xs text-neutral-500">
                (Checked at {new Date(data.timestamp).toLocaleTimeString()})
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-2">
              <div className="rounded-md bg-neutral-950/60 p-3 border border-neutral-800/60">
                <span className="block text-xs text-neutral-500 uppercase tracking-wider">Status</span>
                <span className="text-sm font-semibold text-emerald-400 font-mono capitalize">
                  {data.status}
                </span>
              </div>
              <div className="rounded-md bg-neutral-950/60 p-3 border border-neutral-800/60">
                <span className="block text-xs text-neutral-500 uppercase tracking-wider">API Version</span>
                <span className="text-sm font-semibold text-neutral-200 font-mono">
                  v{data.version}
                </span>
              </div>
              <div className="rounded-md bg-neutral-950/60 p-3 border border-neutral-800/60 col-span-2 sm:col-span-1">
                <span className="block text-xs text-neutral-500 uppercase tracking-wider">Environment</span>
                <span className="text-sm font-semibold text-sky-400 font-mono capitalize">
                  {data.environment}
                </span>
              </div>
            </div>

            {data.services && (
              <div className="pt-2">
                <span className="block text-xs text-neutral-500 mb-2 uppercase tracking-wider">
                  Registered Subsystems
                </span>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(data.services).map(([service, status]) => (
                    <span
                      key={service}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-mono bg-neutral-800/80 text-neutral-300 border border-neutral-700/50"
                    >
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                      {service}: {status}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
