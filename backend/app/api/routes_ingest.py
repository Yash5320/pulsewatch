import asyncio

from fastapi import APIRouter, HTTPException, status

from app.schemas.telemetry import IngestResponse, TelemetryEventIn
from app.services.batch_writer import batch_writer
from app.services.metrics_engine import compute_live_snapshot, record_event

router = APIRouter(prefix="/api/v1", tags=["telemetry"])

@router.post("/ingest", response_model=IngestResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_event(event: TelemetryEventIn) -> IngestResponse:
    try: 
        batch_writer.enqueue(event.model_dump())
    except asyncio.QueueFull as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ingestion buffer full. Try after some time",
        ) from exc

    await record_event(event)
    return IngestResponse(status="accepted", queued=batch_writer.qsize)

@router.get("/metrics/live")
async def get_live_metrics() -> dict:
    return await compute_live_snapshot()

