from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, Index, Integer, String, Text, desc, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ApiEvent(Base):
    __tablename__ = "api_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    service_name: Mapped[str] = mapped_column(String(64), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("ix_api_events_service_ts_desc", "service_name", desc("timestamp")),
        Index("ix_api_events_ts_desc", desc("timestamp")),
        Index(
            "ix_api_events_errors_ts_desc",
            desc("timestamp"),
            postgresql_where=text("status_code >= 500"),
        ),
    )


class AlertLog(Base):
    __tablename__ = "alert_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    service_name: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("ix_alert_logs_triggered_at_desc", desc("triggered_at")),
        Index("ix_alert_logs_service_triggered_desc", "service_name", desc("triggered_at")),
    )
