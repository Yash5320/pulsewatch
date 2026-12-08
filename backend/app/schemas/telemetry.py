from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator


class TelemetryEventIn(BaseModel):
    service_name: str = Field(..., min_length=1, max_length=64, examples=["/payments"])
    endpoint: str = Field(..., min_length=1, max_length=255, examples=["/v1/charge"])
    method: str = Field(..., min_length=1, max_length=10, examples=["POST"])
    status_code: int = Field(..., ge=100, le=599, examples=[200])
    latency_ms: float = Field(..., ge=0.0, le=300_000.0, examples=[42.5])
    timestamp: datetime | None = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("method")
    @classmethod
    def normalize_method(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("timestamp", mode="after")
    @classmethod
    def ensure_utc(cls, v: datetime | None) -> datetime:
        if v is None:
            return datetime.now(UTC)
        return v.replace(tzinfo=UTC) if v.tzinfo is None else v.astimezone(UTC)


class IngestResponse(BaseModel):
    status: str = "accepted"
    queued: int
