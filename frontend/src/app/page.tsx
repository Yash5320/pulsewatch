"use client";

import { Activity } from "lucide-react";
import { AlertFeed } from "@/components/AlertFeed";
import { LatencyChart } from "@/components/LatencyChart";
import { MetricCards } from "@/components/MetricCards";
import { ServiceHealthTable } from "@/components/ServiceHealthTable";
import { StatusBreakdown } from "@/components/StatusBreakdown";
import { usePulseSocket } from "@/hooks/usePulseSocket";

export default function DashboardPage() {
  const { snapshot, chartSeries, alerts, connectionState } = usePulseSocket();

  const statusConfig = {
    connected: { dot: "bg-emerald-400", text: "Live", pill: "border-emerald-500/30 text-emerald-300" },
    connecting: { dot: "bg-amber-400", text: "Connecting", pill: "border-amber-500/30 text-amber-300" },
    reconnecting: { dot: "bg-rose-400", text: "Reconnecting", pill: "border-rose-500/30 text-rose-300" },
  }[connectionState];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-400">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight">PulseWatch</h1>
              <p className="text-xs text-slate-400">Real-Time API Observability & Alerting</p>
            </div>
          </div>

          <div
            className={`flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${statusConfig.pill}`}
          >
            <span className={`h-2 w-2 rounded-full ${statusConfig.dot} animate-pulse`} />
            {statusConfig.text}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        <MetricCards stats={snapshot?.global} />

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <LatencyChart data={chartSeries} />
          </div>
          <StatusBreakdown
            breakdown={snapshot?.global.status_breakdown}
            total={snapshot?.global.total_requests ?? 0}
          />
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <ServiceHealthTable services={snapshot?.services ?? {}} />
          <AlertFeed alerts={alerts} />
        </div>
      </main>
    </div>
  );
}
