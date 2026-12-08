from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.core.database import AsyncSessionLocal, engine, init_db
from app.core.redis import redis_client
from app.main import app
from app.models.telemetry import AlertLog, ApiEvent
from app.services.batch_writer import batch_writer


@pytest.fixture(scope="session", autouse=True)
async def app_lifecycle() -> AsyncGenerator[None, None]:
    await init_db()
    await batch_writer.start()
    yield
    await batch_writer.stop()

    # Clean up test-prefixed rows & Redis keys without disturbing local dev data
    async with AsyncSessionLocal() as session:
        await session.execute(delete(ApiEvent).where(ApiEvent.service_name.like("/test-%")))
        await session.execute(delete(AlertLog).where(AlertLog.service_name.like("/test-%")))
        await session.commit()

    await redis_client.delete(
        "pulsewatch:events:svc:/test-api",
        "pulsewatch:events:svc:/test-billing",
        "pulsewatch:alert_cooldown:/test-billing:high_p95_latency",
        "pulsewatch:alert_cooldown:/test-billing:high_error_rate",
    )
    await redis_client.srem("pulsewatch:services", "/test-api", "/test-billing")
    await redis_client.aclose()
    await engine.dispose()


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
