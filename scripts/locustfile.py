import random
from datetime import UTC, datetime

from locust import HttpUser, between, task


class TelemetryProducer(HttpUser):
    wait_time = between(0.01, 0.05)

    @task(10)
    def ingest_event(self) -> None:
        service = random.choice(["/auth", "/payments", "/search"])
        status_code = random.choices([200, 201, 400, 502], weights=[0.90, 0.05, 0.03, 0.02])[0]
        latency = random.uniform(12.0, 140.0) if status_code < 500 else random.uniform(450.0, 900.0)

        self.client.post(
            "/api/v1/ingest",
            json={
                "service_name": service,
                "endpoint": "/v1/bench",
                "method": "POST",
                "status_code": status_code,
                "latency_ms": round(latency, 2),
                "timestamp": datetime.now(UTC).isoformat(),
            },
        )

    @task(1)
    def read_live_metrics(self) -> None:
        self.client.get("/api/v1/metrics/live")
