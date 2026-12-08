from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.telemetry import AlertLog

router = APIRouter(prefix="/api/v1", tags=["metrics"])


@router.get("/metrics/history")
async def get_metrics_history(
    minutes: int = Query(default=15, ge=1, le=1440),
    bucket_sec: int = Query(default=10, ge=5, le=300),
    service_name: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    since = datetime.now(UTC) - timedelta(minutes=minutes)

    where_clause = "WHERE timestamp >= :since"
    params: dict = {
        "since": since,
        "bucket_interval": timedelta(seconds=bucket_sec),
    }
    if service_name:
        where_clause += " AND service_name = :service_name"
        params["service_name"] = service_name

    query = text(
        f"""
        SELECT
            date_bin(
                :bucket_interval,
                timestamp,
                TIMESTAMPTZ '2020-01-01 00:00:00+00'
            ) AS bucket,
            COUNT(*) AS total_requests,
            COUNT(*) FILTER (WHERE status_code >= 500) AS error_count,
            AVG(latency_ms) AS avg_latency_ms,
            PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms
        FROM api_events
        {where_clause}
        GROUP BY bucket
        ORDER BY bucket ASC
        """
    )

    result = await db.execute(query, params)
    points = [
        {
            "timestamp": row.bucket.isoformat(),
            "total_requests": row.total_requests,
            "rps": round(row.total_requests / bucket_sec, 2),
            "error_count": row.error_count,
            "error_rate_pct": round((row.error_count / row.total_requests) * 100, 2),
            "avg_latency_ms": round(float(row.avg_latency_ms or 0.0), 2),
            "p95_latency_ms": round(float(row.p95_latency_ms or 0.0), 2),
        }
        for row in result.mappings()
    ]
    return {"minutes": minutes, "bucket_sec": bucket_sec, "points": points}


@router.get("/alerts")
async def get_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    service_name: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(AlertLog).order_by(desc(AlertLog.triggered_at)).limit(limit)
    if service_name:
        stmt = stmt.where(AlertLog.service_name == service_name)

    rows = (await db.scalars(stmt)).all()
    return {
        "alerts": [
            {
                "id": a.id,
                "service_name": a.service_name,
                "rule_name": a.rule_name,
                "severity": a.severity,
                "message": a.message,
                "metric_value": a.metric_value,
                "threshold": a.threshold,
                "triggered_at": a.triggered_at.isoformat(),
            }
            for a in rows
        ]
    }
