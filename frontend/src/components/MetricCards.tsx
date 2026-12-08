"use client";

import { Activity, AlertTriangle, Gauge, Server } from "lucide-react";
import type { MetricStats } from "@/types/telemetry";

interface Props {
  stats: MetricStats | undefined;
}

export function MetricCards({ stats }: Props) {
  const rps = stats?.rps ?? 0;
  const p95 = stats?.p95_latency_ms ?? 0;
  const errRate = stats?.error_rate_pct ?? 0;
  const total = stats?.total_requests ?? 0;

  const cards = [
    {
      label: "Live Throughput",
      value: `${rps.toFixed(1)} req/s`,
      sub: "60s sliding window",
      icon: Activity,
      accent: "text-cyan-400",
    },
    {
      label: "p95 Latency",
      value: `${p95.toFixed(1)} ms`,
      sub: `p50: ${(stats?.p50_latency_ms ?? 0).toFixed(1)} ms`,
      icon: Gauge,
      accent: p95 > 500 ? "text-amber-400" : "text-emerald-400",
    },
    {
      label: "5xx Error Rate",
      value: `${errRate.toFixed(2)}%`,
      sub: `${stats?.error_count ?? 0} failed requests`,
      icon: AlertTriangle,
      accent: errRate > 5 ? "text-rose-400" : "text-emerald-400",
    },
    {
      label: "Window Volume",
      value: total.toLocaleString(),
      sub: "events in last 60s",
      icon: Server,
      accent: "text-indigo-400",
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div
            key={card.label}
            className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 shadow-sm"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
                {card.label}
              </span>
              <Icon className={`h-4 w-4 ${card.accent}`} />
            </div>
            <div className={`mt-2 text-2xl font-semibold tabular-nums ${card.accent}`}>
              {card.value}
            </div>
            <div className="mt-1 text-xs text-slate-500">{card.sub}</div>
          </div>
        );
      })}
    </div>
  );
}
