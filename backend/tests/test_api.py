import asyncio

from httpx import AsyncClient

from app.services.alert_engine import evaluate_alerts
from app.services.metrics_engine import compute_live_snapshot


async def test_health_endpoint(client: AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"status": "ok", "postgres": "ok", "redis": "ok"}


async def test_ingest_validation_rejects_invalid_status(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/ingest",
        json={
            "service_name": "/test-api",
            "endpoint": "/v1/ping",
            "method": "GET",
            "status_code": 999,
            "latency_ms": 12.0,
        },
    )
    assert resp.status_code == 422


async def test_ingest_updates_redis_and_flushes_to_postgres(client: AsyncClient) -> None:
    for status, lat in [(200, 25.0), (502, 310.5)]:
        resp = await client.post(
            "/api/v1/ingest",
            json={
                "service_name": "/test-api",
                "endpoint": "/v1/items",
                "method": "get",
                "status_code": status,
                "latency_ms": lat,
            },
        )
        assert resp.status_code == 202

    live_resp = await client.get("/api/v1/metrics/live")
    assert live_resp.status_code == 200
    svc = live_resp.json()["services"]["/test-api"]
    assert svc["total_requests"] >= 2
    assert svc["error_count"] >= 1

# Wait past BATCH_FLUSH_INTERVAL_SEC (1.0s) so batch_writer flushes to Postgres
    await asyncio.sleep(1.3)
    hist_resp = await client.get(
        "/api/v1/metrics/history",
        params={"minutes": 5, "bucket_sec": 10, "service_name": "/test-api"},
    )    
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()["points"]) >= 1


async def test_alert_engine_triggers_and_enforces_cooldown(client: AsyncClient) -> None:
    for _ in range(6):
        resp = await client.post(
            "/api/v1/ingest",
            json={
                "service_name": "/test-billing",
                "endpoint": "/v1/pay",
                "method": "POST",
                "status_code": 503,
                "latency_ms": 950.0,
            },
        )
        assert resp.status_code == 202

    snapshot = await compute_live_snapshot()
    first_run = await evaluate_alerts(snapshot)
    rules = {a["rule_name"] for a in first_run if a["service_name"] == "/test-billing"}
    assert "high_p95_latency" in rules
    assert "high_error_rate" in rules

    # Immediate second evaluation must be suppressed by the 30s Redis cooldown
    second_run = await evaluate_alerts(snapshot)
    suppressed = [a for a in second_run if a["service_name"] == "/test-billing"]
    assert suppressed == []

    alerts_resp = await client.get("/api/v1/alerts?service_name=/test-billing")
    assert alerts_resp.status_code == 200
    assert len(alerts_resp.json()["alerts"]) >= 2
