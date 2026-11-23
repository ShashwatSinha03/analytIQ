import { SystemStatus } from "@/components/SystemStatus";
import { Database, LineChart, BrainCircuit, ShieldCheck, Layers } from "lucide-react";

export default function Home() {
  return (
    <div className="min-h-screen flex flex-col bg-neutral-950 text-neutral-100">
      {/* Top Navigation Bar */}
      <header className="border-b border-neutral-800/80 bg-neutral-950/80 backdrop-blur sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center font-bold text-white shadow-lg shadow-blue-500/20">
              Q
            </div>
            <div>
              <span className="font-bold text-lg tracking-tight text-white">AnalytIQ</span>
              <span className="ml-2 text-xs font-mono px-2 py-0.5 rounded bg-neutral-800 text-neutral-400 border border-neutral-700">
                Sprint 0 · Foundation
              </span>
            </div>
          </div>

          <div className="flex items-center gap-4 text-xs text-neutral-400 font-mono">
            <span>Next.js 15</span>
            <span className="text-neutral-600">/</span>
            <span>FastAPI</span>
            <span className="text-neutral-600">/</span>
            <span>DuckDB</span>
          </div>
        </div>
      </header>

      {/* Main Workspace Shell */}
      <main className="flex-1 max-w-6xl mx-auto w-full px-6 py-10 space-y-10">
        {/* Hero Banner */}
        <section className="space-y-3">
          <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
            AI-Powered Data Investigation Platform
          </h1>
          <p className="text-neutral-400 max-w-3xl leading-relaxed text-base">
            AnalytIQ combines statistical rigor, high-performance in-process analytics,
            and controlled agentic reasoning to test hypotheses and uncover evidence-backed insights.
          </p>
        </section>

        {/* Backend Communication & System Health Card */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-neutral-400">
              Infrastructure Connectivity
            </h2>
            <span className="text-xs text-neutral-500">FastAPI &lt;-&gt; Next.js</span>
          </div>
          <SystemStatus />
        </section>

        {/* Planned Architecture Pipeline Blueprint */}
        <section className="space-y-4">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-neutral-400">
            Sprint Architectural Blueprint
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="p-4 rounded-xl border border-neutral-800/80 bg-neutral-900/40">
              <div className="flex items-center gap-2 text-blue-400 mb-2">
                <Database className="w-4 h-4" />
                <h3 className="text-sm font-semibold text-neutral-200">1. Data Engine</h3>
              </div>
              <p className="text-xs text-neutral-400 leading-relaxed">
                Ingestion, type inference, schema validation, and DuckDB analytical queries.
              </p>
              <div className="mt-3 text-[10px] font-mono text-neutral-500">Planned · Sprint 1-2</div>
            </div>

            <div className="p-4 rounded-xl border border-neutral-800/80 bg-neutral-900/40">
              <div className="flex items-center gap-2 text-amber-400 mb-2">
                <LineChart className="w-4 h-4" />
                <h3 className="text-sm font-semibold text-neutral-200">2. Analytics &amp; ML</h3>
              </div>
              <p className="text-xs text-neutral-400 leading-relaxed">
                SciPy statistical tests, distribution profiling, and scikit-learn anomaly detection.
              </p>
              <div className="mt-3 text-[10px] font-mono text-neutral-500">Planned · Sprint 3</div>
            </div>

            <div className="p-4 rounded-xl border border-neutral-800/80 bg-neutral-900/40">
              <div className="flex items-center gap-2 text-purple-400 mb-2">
                <BrainCircuit className="w-4 h-4" />
                <h3 className="text-sm font-semibold text-neutral-200">3. Reasoning Layer</h3>
              </div>
              <p className="text-xs text-neutral-400 leading-relaxed">
                Groq API integration with provider abstraction and analytical query translation.
              </p>
              <div className="mt-3 text-[10px] font-mono text-neutral-500">Planned · Sprint 4</div>
            </div>

            <div className="p-4 rounded-xl border border-neutral-800/80 bg-neutral-900/40">
              <div className="flex items-center gap-2 text-emerald-400 mb-2">
                <ShieldCheck className="w-4 h-4" />
                <h3 className="text-sm font-semibold text-neutral-200">4. Investigation</h3>
              </div>
              <p className="text-xs text-neutral-400 leading-relaxed">
                Evidence verification, automated hypothesis synthesis, and reproducible reports.
              </p>
              <div className="mt-3 text-[10px] font-mono text-neutral-500">Planned · Sprint 5</div>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-neutral-800/80 py-6 text-center text-xs text-neutral-500">
        AnalytIQ Engineering Platform &bull; Sprint 0 Architecture Foundation Verified
      </footer>
    </div>
  );
}
