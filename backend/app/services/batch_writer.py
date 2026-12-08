import asyncio
import logging

from sqlalchemy import insert

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.telemetry import ApiEvent

logger = logging.getLogger(__name__)

class BatchWriter:
    def __init__(self, max_queue_size: int = 10_000) -> None:
        self._queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=max_queue_size)
        self._task: asyncio.Task | None = None
        self._running = False

    @property
    def qsize(self) -> int:
        return self._queue.qsize()

    def enqueue(self, event_data: dict) -> None:
        self._queue.put_nowait(event_data)

    async def start(self) -> None:
        self._running = True
        self._task = asyncio.create_task(self._flush_loop(), name="postgres-batch-writer")

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self._drain_remaining()

    async def _flush_loop(self) -> None:
        loop = asyncio.get_running_loop()
        while self._running:
            batch: list[dict] = []
            deadline = loop.time() + settings.BATCH_FLUSH_INTERVAL_SEC

            while len(batch)<settings.BATCH_SIZE:
                remaining = deadline - loop.time()
                if remaining <=0:
                    break
                try:
                    item = await asyncio.wait_for(self._queue.get(), timeout=remaining)
                    batch.append(item)
                except TimeoutError:
                    break
            if batch:
                await self._write_batch(batch)

    async def _drain_remaining(self) -> None:
        batch: list[dict] = []
        while not self._queue.empty():
            batch.append(self._queue.get_nowait())
            if len(batch) >= settings.BATCH_SIZE:
                await self._write_batch(batch)
                batch.clear()
        if batch:
            await self._write_batch(batch)

    async def _write_batch(self, batch: list[dict]) -> None:
        try:
            async with AsyncSessionLocal() as session:
                await session.execute(insert(ApiEvent), batch)
                await session.commit()
        except Exception:
            logger.exception("Failed to flush batch of %d events to Postgres", len(batch))

batch_writer = BatchWriter()
