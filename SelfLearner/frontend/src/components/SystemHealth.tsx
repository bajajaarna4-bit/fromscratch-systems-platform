"use client";

import React, { useEffect, useState } from "react";
import { Activity, CheckCircle2, Clock, Server, AlertCircle } from "lucide-react";
import { fetchHealthStatus, HealthResponse } from "@/lib/api";

export function SystemHealth() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    async function load() {
      const data = await fetchHealthStatus();
      if (mounted) {
        setHealth(data);
        setLoading(false);
      }
    }
    load();
    const interval = setInterval(load, 10000);
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, []);

  const isHealthy = health?.status === "ok";

  return (
    <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-6 backdrop-blur-sm shadow-xl">
      <div className="flex items-center justify-between pb-4 border-b border-slate-800">
        <div className="flex items-center space-x-3">
          <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-white">System Health & Scaffolding Status</h2>
            <p className="text-xs text-slate-400">Live heartbeat from FastAPI backend (`/health`)</p>
          </div>
        </div>

        <div className="flex items-center space-x-2">
          {loading ? (
            <span className="text-xs text-slate-400 animate-pulse">Connecting...</span>
          ) : isHealthy ? (
            <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs font-medium">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Operational</span>
            </div>
          ) : (
            <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-amber-500/10 border border-amber-500/20 text-amber-400 text-xs font-medium">
              <AlertCircle className="w-3.5 h-3.5" />
              <span>Scaffold Standby</span>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-4">
        <div className="p-3.5 rounded-lg bg-slate-950/50 border border-slate-800/80">
          <div className="flex items-center space-x-2 text-slate-400 text-xs mb-1">
            <Server className="w-3.5 h-3.5" />
            <span>Environment</span>
          </div>
          <div className="text-sm font-semibold text-white uppercase tracking-wider">
            {health?.environment || "development"}
          </div>
        </div>

        <div className="p-3.5 rounded-lg bg-slate-950/50 border border-slate-800/80">
          <div className="flex items-center space-x-2 text-slate-400 text-xs mb-1">
            <Clock className="w-3.5 h-3.5" />
            <span>Uptime</span>
          </div>
          <div className="text-sm font-semibold text-white">
            {health ? `${health.uptime_seconds}s` : "--"}
          </div>
        </div>

        <div className="p-3.5 rounded-lg bg-slate-950/50 border border-slate-800/80">
          <div className="flex items-center space-x-2 text-slate-400 text-xs mb-1">
            <Activity className="w-3.5 h-3.5" />
            <span>Python Core</span>
          </div>
          <div className="text-sm font-semibold text-emerald-400">Python 3.11</div>
        </div>

        <div className="p-3.5 rounded-lg bg-slate-950/50 border border-slate-800/80">
          <div className="flex items-center space-x-2 text-slate-400 text-xs mb-1">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>API Gateway</span>
          </div>
          <div className="text-sm font-semibold text-indigo-400">FastAPI 0.110+</div>
        </div>
      </div>
    </div>
  );
}
