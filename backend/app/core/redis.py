import redis.asyncio as aioredis

from app.core.config import settings

METRICS_CHANNEL = "pulsewatch:metrics"

redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)


