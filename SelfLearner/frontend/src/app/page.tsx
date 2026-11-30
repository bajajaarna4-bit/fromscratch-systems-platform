import React from "react";
import { Header } from "@/components/Header";
import { SystemHealth } from "@/components/SystemHealth";
import { ArchitectureOverview } from "@/components/ArchitectureOverview";
import { Terminal, BookOpen, Layers, PlayCircle, ExternalLink } from "lucide-react";

export default function DashboardPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#090d16] text-slate-100">
      <Header />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        {/* Hero Section */}
        <div className="relative overflow-hidden rounded-2xl bg-gradient-to-b from-indigo-950/40 via-slate-900/60 to-slate-950 border border-indigo-500/20 p-8 sm:p-10 shadow-2xl">
          <div className="relative z-10 max-w-3xl">
            <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 text-xs font-semibold mb-4">
              <span>🚀 Autonomous Self-Improving Loop</span>
            </div>
            <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white">
              SelfLearner Mission Control
            </h1>
            <p className="mt-3 text-sm sm:text-base text-slate-300 leading-relaxed">
              Scaffolding active. Ready for self-learning agent loop implementation: plan tasks,
              execute code securely in isolated sandboxes, evaluate output criteria, and synthesize
              learned skills directly into permanent memory.
            </p>

            <div className="mt-6 flex flex-wrap gap-3">
              <a
                href="http://localhost:8000/docs"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center space-x-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow-lg shadow-indigo-600/30 transition-colors"
              >
                <BookOpen className="w-4 h-4" />
                <span>FastAPI Swagger Docs</span>
                <ExternalLink className="w-3 h-3 ml-0.5 opacity-70" />
              </a>

              <a
                href="http://localhost:8000/health"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center space-x-2 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold transition-colors"
              >
                <Terminal className="w-4 h-4" />
                <span>Raw /health JSON</span>
                <ExternalLink className="w-3 h-3 ml-0.5 opacity-70" />
              </a>
            </div>
          </div>
        </div>

        {/* Live System Health */}
        <SystemHealth />

        {/* Architecture Modules */}
        <ArchitectureOverview />

        {/* Quick Commands & Scaffolding Checklist */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
          <div className="bg-slate-900/50 border border-slate-800 rounded-xl p-6">
            <div className="flex items-center space-x-2.5 mb-4">
              <Terminal className="w-4 h-4 text-indigo-400" />
              <h3 className="text-sm font-semibold text-white">Docker Compose Commands</h3>
            </div>
            <div className="bg-slate-950 rounded-lg p-3.5 border border-slate-800/80 font-mono text-xs text-slate-300 space-y-2">
              <div className="text-slate-500"># Start backend, frontend & sandbox</div>
              <div className="text-emerald-400 font-medium">docker compose up --build</div>
              <div className="text-slate-500 pt-1"># Health check probe</div>
              <div className="text-indigo-300">curl http://localhost:8000/health</div>
            </div>
          </div>

          <div className="bg-slate-900/50 border border-slate-800 rounded-xl p-6">
            <div className="flex items-center space-x-2.5 mb-4">
              <Layers className="w-4 h-4 text-emerald-400" />
              <h3 className="text-sm font-semibold text-white">Scaffolding Status</h3>
            </div>
            <ul className="space-y-2 text-xs text-slate-300">
              <li className="flex items-center justify-between py-1 border-b border-slate-800/60">
                <span>FastAPI Backend Gateway</span>
                <span className="text-emerald-400 font-medium font-mono">Ready (8000)</span>
              </li>
              <li className="flex items-center justify-between py-1 border-b border-slate-800/60">
                <span>Next.js + Tailwind Dashboard</span>
                <span className="text-emerald-400 font-medium font-mono">Ready (3000)</span>
              </li>
              <li className="flex items-center justify-between py-1 border-b border-slate-800/60">
                <span>Structured JSON Logging</span>
                <span className="text-emerald-400 font-medium font-mono">Configured</span>
              </li>
              <li className="flex items-center justify-between py-1">
                <span>Isolated Execution Sandbox</span>
                <span className="text-indigo-400 font-medium font-mono">Configured</span>
              </li>
            </ul>
          </div>
        </div>
      </main>

      <footer className="border-t border-slate-800/80 py-6 text-center text-xs text-slate-500">
        SelfLearner System Scaffolding &copy; {new Date().getFullYear()} &bull; Python 3.11 &bull; Next.js 14 &bull; Docker Compose
      </footer>
    </div>
  );
}
