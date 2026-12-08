"use client";

import { useEffect, useRef, useState } from "react";
import type { AlertItem, ChartPoint, LiveSnapshot } from "@/types/telemetry";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws/metrics";
const MAX_POINTS = 60;
const MAX_ALERTS = 50;

export type ConnectionState = "connecting" | "connected" | "reconnecting";

function formatTime(msOrIso: number | string): string {
  return new Date(msOrIso).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function usePulseSocket() {
  const [snapshot, setSnapshot] = useState<LiveSnapshot | null>(null);
  const [chartSeries, setChartSeries] = useState<ChartPoint[]>([]);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [connectionState, setConnectionState] = useState<ConnectionState>("connecting");

  const retryCount = useRef(0);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let active = true;

    // 1. Hydrate historical chart + past alerts on mount
    async function hydrateInitial() {
      try {
        const [histRes, alertRes] = await Promise.all([
          fetch(`${API_URL}/api/v1/metrics/history?minutes=10&bucket_sec=10`),
          fetch(`${API_URL}/api/v1/alerts?limit=30`),
        ]);

        if (!active) return;

        if (histRes.ok) {
          const histJson = await histRes.json();
          const initialPoints: ChartPoint[] = (histJson.points ?? []).slice(-MAX_POINTS).map(
            (p: {
              timestamp: string;
              p95_latency_ms: number;
              avg_latency_ms: number;
              rps: number;
              error_rate_pct: number;
            }) => ({
              timeLabel: formatTime(p.timestamp),
              p95_latency_ms: p.p95_latency_ms,
              p50_latency_ms: p.avg_latency_ms,
              rps: p.rps,
              error_rate_pct: p.error_rate_pct,
            })
          );
          setChartSeries(initialPoints);
        }

        if (alertRes.ok) {
          const alertJson = await alertRes.json();
          setAlerts(alertJson.alerts ?? []);
        }
      } catch {
        // Backend might still be booting; WebSocket reconnect will recover
      }
    }

    hydrateInitial();

    // 2. Connect WebSocket with exponential backoff auto-reconnect
    let ws: WebSocket | null = null;

    function connect() {
      if (!active) return;
      ws = new WebSocket(WS_URL);

      ws.onopen = () => {
        if (!active) return;
        retryCount.current = 0;
        setConnectionState("connected");
      };

      ws.onmessage = (event) => {
        if (!active) return;
        const data: LiveSnapshot = JSON.parse(event.data);
        setSnapshot(data);

        const nextPoint: ChartPoint = {
          timeLabel: formatTime(data.timestamp_ms),
          p95_latency_ms: data.global.p95_latency_ms,
          p50_latency_ms: data.global.p50_latency_ms,
          rps: data.global.rps,
          error_rate_pct: data.global.error_rate_pct,
        };

        setChartSeries((prev) => [...prev.slice(-(MAX_POINTS - 1)), nextPoint]);

        if (data.alerts && data.alerts.length > 0) {
          setAlerts((prev) => {
            const seen = new Set(prev.map((a) => `${a.id ?? ""}-${a.triggered_at}-${a.rule_name}`));
            const fresh = data.alerts.filter(
              (a) => !seen.has(`${a.id ?? ""}-${a.triggered_at}-${a.rule_name}`)
            );
            return [...fresh, ...prev].slice(0, MAX_ALERTS);
          });
        }
      };

      ws.onclose = () => {
        if (!active) return;
        setConnectionState("reconnecting");
        const delayMs = Math.min(1000 * 2 ** retryCount.current, 15000);
        retryCount.current += 1;
        reconnectTimer.current = setTimeout(connect, delayMs);
      };

      ws.onerror = () => {
        ws?.close();
      };
    }

    connect();

    return () => {
      active = false;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      ws?.close();
    };
  }, []);

  return { snapshot, chartSeries, alerts, connectionState };
}
