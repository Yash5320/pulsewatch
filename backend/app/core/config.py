from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV) if ROOT_ENV.exists() else ".env",
        extra="ignore",
    )

    DATABASE_URL: str = "postgresql+asyncpg://pulsewatch:pulsewatch_dev@localhost:5432/pulsewatch"
    REDIS_URL: str = "redis://localhost:6379/0"
    CORS_ORIGINS: str = "http://localhost:3000"

    BATCH_SIZE: int = 100
    BATCH_FLUSH_INTERVAL_SEC: float = 1.0
    METRICS_WINDOW_SEC: int = 60

    ALERT_P95_THRESHOLD_MS: float = 500.0
    ALERT_ERROR_RATE_THRESHOLD_PCT: float = 5.0
    ALERT_COOLDOWN_SEC: int = 30
    ALERT_MIN_SAMPLES: int = 5

    @property
    def async_database_url(self) -> str:
        if self.DATABASE_URL.startswith("postgres://"):
            return self.DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
        if self.DATABASE_URL.startswith("postgresql://") and "+asyncpg" not in self.DATABASE_URL:
            return self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
        return self.DATABASE_URL

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
