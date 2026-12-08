"use client";

import { Bell } from "lucide-react";
import type { AlertItem } from "@/types/telemetry";

interface Props {
  alerts: AlertItem[];
}

export function AlertFeed({ alerts }: Props) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Live Alert Feed</h2>
          <p className="text-xs text-slate-400">Anomaly triggers with 30s cooldown</p>
        </div>
        <Bell className="h-4 w-4 text-slate-400" />
      </div>

      <div className="max-h-72 space-y-2.5 overflow-y-auto pr-1">
        {alerts.length === 0 && (
          <div className="py-8 text-center text-xs text-slate-500">
            No active anomalies detected.
          </div>
        )}
        {alerts.map((alert, idx) => {
          const isCrit = alert.severity === "critical";
          return (
            <div
              key={`${alert.id ?? idx}-${alert.triggered_at}`}
              className={`rounded-lg border p-3 text-xs ${
                isCrit
                  ? "border-rose-500/30 bg-rose-950/25"
                  : "border-amber-500/30 bg-amber-950/25"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                      isCrit ? "bg-rose-500/20 text-rose-300" : "bg-amber-500/20 text-amber-300"
                    }`}
                  >
                    {alert.severity}
                  </span>
                  <span className="font-mono font-medium text-slate-200">{alert.service_name}</span>
                </div>
                <span className="tabular-nums text-[11px] text-slate-400">
                  {new Date(alert.triggered_at).toLocaleTimeString()}
                </span>
              </div>
              <p className="mt-1.5 text-slate-300">{alert.message}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
