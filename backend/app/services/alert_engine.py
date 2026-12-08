from datetime import UTC, datetime

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.redis import redis_client
from app.models.telemetry import AlertLog


async def _try_acquire_cooldown(service_name: str, rule_name: str) -> bool:
    key = f"pulsewatch:alert_cooldown:{service_name}:{rule_name}"
    acquired = await redis_client.set(key, "1", nx=True, ex=settings.ALERT_COOLDOWN_SEC)
    return bool(acquired)


async def evaluate_alerts(snapshot: dict) -> list[dict]:
    triggered: list[dict] = []
    services: dict[str, dict] = snapshot.get("services", {})

    for service_name, stats in services.items():
        if stats["total_requests"] < settings.ALERT_MIN_SAMPLES:
            continue

        candidates: list[dict] = []

        # Rule 1: High p95 latency
        p95 = stats["p95_latency_ms"]
        if p95 > settings.ALERT_P95_THRESHOLD_MS:
            severity = "critical" if p95 > settings.ALERT_P95_THRESHOLD_MS * 2 else "warning"
            candidates.append(
                {
                    "service_name": service_name,
                    "rule_name": "high_p95_latency",
                    "severity": severity,
                    "message": (
                        f"{service_name} p95 latency at {p95:.1f}ms "
                        f"(threshold: {settings.ALERT_P95_THRESHOLD_MS:.0f}ms)"
                    ),
                    "metric_value": p95,
                    "threshold": settings.ALERT_P95_THRESHOLD_MS,
                }
            )

        # Rule 2: High 5xx error rate
        err_rate = stats["error_rate_pct"]
        if err_rate > settings.ALERT_ERROR_RATE_THRESHOLD_PCT:
            candidates.append(
                {
                    "service_name": service_name,
                    "rule_name": "high_error_rate",
                    "severity": "critical",
                    "message": (
                        f"{service_name} 5xx error rate at {err_rate:.1f}% "
                        f"(threshold: {settings.ALERT_ERROR_RATE_THRESHOLD_PCT:.1f}%)"
                    ),
                    "metric_value": err_rate,
                    "threshold": settings.ALERT_ERROR_RATE_THRESHOLD_PCT,
                }
            )

        for alert_data in candidates:
            if await _try_acquire_cooldown(service_name, alert_data["rule_name"]):
                triggered.append(alert_data)

    if triggered:
        now = datetime.now(UTC)
        async with AsyncSessionLocal() as session:
            rows = [AlertLog(**item, triggered_at=now) for item in triggered]
            session.add_all(rows)
            await session.commit()
            for row, item in zip(rows, triggered, strict=True):
                item["id"] = row.id
                item["triggered_at"] = row.triggered_at.isoformat()

    return triggered
