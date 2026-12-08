from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes_ingest import router as ingest_router
from app.api.routes_metrics import router as metrics_router
from app.api.routes_ws import router as ws_router
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine, init_db
from app.core.redis import redis_client
from app.services.batch_writer import batch_writer
from app.services.ws_manager import ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await batch_writer.start()
    await ws_manager.start()
    try:
        yield
    finally:
        await ws_manager.stop()
        await batch_writer.stop()
        await redis_client.aclose()
        await engine.dispose()


app = FastAPI(title="PulseWatch API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest_router)
app.include_router(metrics_router)
app.include_router(ws_router)


@app.get("/health")
async def health() -> dict:
    async with AsyncSessionLocal() as session:
        await session.execute(text("SELECT 1"))
    redis_ok = await redis_client.ping()
    return {"status": "ok", "postgres": "ok", "redis": "ok" if redis_ok else "down"}
