"use client";

import type { StatusBreakdown as BreakdownType } from "@/types/telemetry";

interface Props {
  breakdown: BreakdownType | undefined;
  total: number;
}

const BUCKETS = [
  { key: "2xx" as const, label: "2xx Success", color: "bg-emerald-500" },
  { key: "3xx" as const, label: "3xx Redirect", color: "bg-sky-500" },
  { key: "4xx" as const, label: "4xx Client Err", color: "bg-amber-500" },
  { key: "5xx" as const, label: "5xx Server Err", color: "bg-rose-500" },
];

export function StatusBreakdown({ breakdown, total }: Props) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
      <h2 className="text-sm font-semibold text-slate-100">HTTP Status Breakdown</h2>
      <p className="mb-5 text-xs text-slate-400">Distribution in current 60s window</p>

      <div className="space-y-4">
        {BUCKETS.map((b) => {
          const count = breakdown?.[b.key] ?? 0;
          const pct = total > 0 ? (count / total) * 100 : 0;
          return (
            <div key={b.key}>
              <div className="mb-1.5 flex justify-between text-xs">
                <span className="font-medium text-slate-300">{b.label}</span>
                <span className="tabular-nums text-slate-400">
                  {count.toLocaleString()} ({pct.toFixed(1)}%)
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${b.color}`}
                  style={{ width: `${Math.min(pct, 100)}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
