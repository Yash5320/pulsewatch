from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
engine = create_async_engine(settings.async_database_url, pool_pre_ping=True)

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    from app.models import telemetry  # noqa: F401  # register models on Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
