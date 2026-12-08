import asyncio
import json
import logging

from fastapi import WebSocket

from app.core.redis import METRICS_CHANNEL, redis_client
from app.services.alert_engine import evaluate_alerts
from app.services.metrics_engine import compute_live_snapshot

logger = logging.getLogger(__name__)

class WebSocketManager:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._subscriber_task: asyncio.Task | None = None
        self._publisher_task: asyncio.Task | None = None
        self._running = False

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    async def broadcast(self, message: str) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)

    async def start(self) -> None:
        self._running = True
        self._subscriber_task = asyncio.create_task(self._redis_listener(), name="ws-redis-sub")
        self._publisher_task = asyncio.create_task(self._metrics_tick_loop(), name="metrics-tick")

    async def stop(self) -> None:
        self._running = False
        for task in (self._publisher_task, self._subscriber_task):
            if task:
                task.cancel()
                try: 
                    await task
                except asyncio.CancelledError:
                    pass

    async def _redis_listener(self) -> None:
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(METRICS_CHANNEL)
        try:
            async for msg in pubsub.listen():
                if not self._running:
                    break
                if msg["type"] == "message":
                    await self.broadcast(msg["data"])
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Redis Pub/Sub listener error")
        finally:
            await pubsub.unsubscribe(METRICS_CHANNEL)
            await pubsub.aclose()

    async def _metrics_tick_loop(self) -> None:
        while self._running:
            try:
                snapshot = await compute_live_snapshot()
                snapshot["alerts"] = await evaluate_alerts(snapshot)
                await redis_client.publish(METRICS_CHANNEL, json.dumps(snapshot))
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Metrics tick loop error")
            await asyncio.sleep(1.0)

ws_manager = WebSocketManager()
