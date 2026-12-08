import math
import time
import uuid

from app.core.config import settings
from app.core.redis import redis_client
from app.schemas.telemetry import TelemetryEventIn

SERVICES_SET_KEY = "pulsewatch:services"
GLOBAL_WINDOW_KEY = "pulsewatch:events:all"

def _service_key(service_name: str) -> str:
    return f"pulsewatch:events:svc:{service_name}"

def _percentile(sorted_vals: list[float], p: float) -> float:
    """ Latency of 100*p percent queries was lower the returned val"""
    if not sorted_vals:
        return 0.0
    idx = max(0, math.ceil(p*len(sorted_vals))-1)
    return round(sorted_vals[idx],2)

def _summarize_members(members: list[str], window_sec: int) -> dict:
    total = len(members)
    if total==0:
        return {
            "total_requests": 0,
            "rps": 0.0,
            "error_count": 0,
            "error_rate_pct": 0.0,
            "p50_latency_ms": 0.0,
            "p95_latency_ms": 0.0,
            "p99_latency_ms": 0.0,
            "status_breakdown": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0},
        }

    latencies: list[float] = []
    breakdown = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    errors = 0

    for m in members:
        _, status_str, latency_str, _ = m.split(":")
        status = int(status_str)
        latencies.append(float(latency_str))

        if 200 <= status < 300:
            breakdown["2xx"] += 1
        elif 300 <= status < 400:
            breakdown["3xx"] += 1
        elif 400 <= status < 500:
            breakdown["4xx"] += 1
        elif status >=500:
            breakdown["5xx"] += 1
            errors += 1

    
    latencies.sort()
    return {
        "total_requests": total,
        "rps": round(total/window_sec, 2),
        "error_count": errors,
        "error_rate_pct": round((errors/total)*100,2),
        "p50_latency_ms": _percentile(latencies, 0.5),
        "p95_latency_ms": _percentile(latencies, 0.95),
        "p99_latency_ms": _percentile(latencies, 0.99),
        "status_breakdown": breakdown,
    }

async def record_event(event: TelemetryEventIn) -> None:
    ts_ms = int(event.timestamp.timestamp() * 1000)
    cutoff_ms = ts_ms - (settings.METRICS_WINDOW_SEC * 1000)
    ttl_sec = settings.METRICS_WINDOW_SEC * 2
    member = f"{ts_ms}:{event.status_code}:{event.latency_ms:.2f}:{uuid.uuid4().hex[:8]}"
    svc_key = _service_key(event.service_name)

    async with redis_client.pipeline(transaction=False) as pipe:
        pipe.sadd(SERVICES_SET_KEY, event.service_name)
        pipe.zadd(GLOBAL_WINDOW_KEY, {member: ts_ms})
        pipe.zremrangebyscore(GLOBAL_WINDOW_KEY, "-inf", cutoff_ms)
        pipe.expire(GLOBAL_WINDOW_KEY, ttl_sec)

        pipe.zadd(svc_key, {member: ts_ms})
        pipe.zremrangebyscore(svc_key, "-inf", cutoff_ms)
        pipe.expire(svc_key, ttl_sec)
        await pipe.execute()

async def compute_live_snapshot() -> dict:
    window_sec = settings.METRICS_WINDOW_SEC
    now_ms = int(time.time() * 1000)
    cutoff_ms = now_ms - (window_sec * 1000)

    services = sorted(await redis_client.smembers(SERVICES_SET_KEY))

    async with redis_client.pipeline(transaction=False) as pipe:
        pipe.zrangebyscore(GLOBAL_WINDOW_KEY, cutoff_ms, "+inf")
        for svc in services:
            pipe.zrangebyscore(_service_key(svc), cutoff_ms, "+inf")

        results = await pipe.execute()

    global_metrics = _summarize_members(results[0], window_sec)
    per_service = {
        svc: _summarize_members(results[i+1], window_sec)
        for i, svc in enumerate(services)
    }

    return {
        "timestamp_ms": now_ms,
        "window_sec": window_sec,
        "global": global_metrics,
        "services": per_service,
    }
