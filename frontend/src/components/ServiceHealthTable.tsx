"use client";

import type { MetricStats } from "@/types/telemetry";

interface Props {
  services: Record<string, MetricStats>;
}

export function ServiceHealthTable({ services }: Props) {
  const entries = Object.entries(services);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
      <h2 className="text-sm font-semibold text-slate-100">Service Health</h2>
      <p className="mb-4 text-xs text-slate-400">Per-microservice SLIs (60s window)</p>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400">
              <th className="pb-2.5 font-medium">Service</th>
              <th className="pb-2.5 font-medium">Status</th>
              <th className="pb-2.5 text-right font-medium">RPS</th>
              <th className="pb-2.5 text-right font-medium">p95</th>
              <th className="pb-2.5 text-right font-medium">5xx %</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {entries.length === 0 && (
              <tr>
                <td colSpan={5} className="py-6 text-center text-slate-500">
                  Waiting for telemetry...
                </td>
              </tr>
            )}
            {entries.map(([name, s]) => {
              const isCritical = s.error_rate_pct > 5 || s.p95_latency_ms > 1000;
              const isWarning = !isCritical && s.p95_latency_ms > 500;
              const badge = isCritical
                ? "bg-rose-500/15 text-rose-400 border-rose-500/30"
                : isWarning
                  ? "bg-amber-500/15 text-amber-400 border-amber-500/30"
                  : "bg-emerald-500/15 text-emerald-400 border-emerald-500/30";
              const label = isCritical ? "Critical" : isWarning ? "Degraded" : "Healthy";

              return (
                <tr key={name} className="hover:bg-slate-800/30">
                  <td className="py-3 font-mono font-medium text-slate-200">{name}</td>
                  <td className="py-3">
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] ${badge}`}>
                      {label}
                    </span>
                  </td>
                  <td className="py-3 text-right tabular-nums text-slate-300">
                    {s.rps.toFixed(1)}
                  </td>
                  <td className="py-3 text-right tabular-nums text-slate-300">
                    {s.p95_latency_ms.toFixed(0)} ms
                  </td>
                  <td className="py-3 text-right tabular-nums text-slate-300">
                    {s.error_rate_pct.toFixed(1)}%
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
