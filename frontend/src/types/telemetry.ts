export interface StatusBreakdown {
  "2xx": number;
  "3xx": number;
  "4xx": number;
  "5xx": number;
}

export interface MetricStats {
  total_requests: number;
  rps: number;
  error_count: number;
  error_rate_pct: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  p99_latency_ms: number;
  status_breakdown: StatusBreakdown;
}

export interface AlertItem {
  id?: number;
  service_name: string;
  rule_name: string;
  severity: "warning" | "critical" | string;
  message: string;
  metric_value: number;
  threshold: number;
  triggered_at: string;
}

export interface LiveSnapshot {
  timestamp_ms: number;
  window_sec: number;
  global: MetricStats;
  services: Record<string, MetricStats>;
  alerts: AlertItem[];
}

export interface ChartPoint {
  timeLabel: string;
  p95_latency_ms: number;
  p50_latency_ms: number;
  rps: number;
  error_rate_pct: number;
}
