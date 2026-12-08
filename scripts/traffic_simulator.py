import argparse
import asyncio
import random
import time
from datetime import UTC, datetime

import httpx

SERVICES = {
    "/auth": {
        "endpoints": [("POST", "/v1/login"), ("POST", "/v1/refresh"), ("GET", "/v1/session")],
        "base_latency": (15.0, 60.0),
    },
    "/payments": {
        "endpoints": [("POST", "/v1/charge"), ("GET", "/v1/invoices"), ("POST", "/v1/refund")],
        "base_latency": (35.0, 120.0),
    },
    "/search": {
        "endpoints": [("GET", "/v1/query"), ("GET", "/v1/autocomplete")],
        "base_latency": (10.0, 50.0),
    },
}


class IncidentState:
    """Periodically injects realistic latency spikes or 5xx waves on a random service."""

    def __init__(self) -> None:
        self.active_service: str | None = None
        self.mode: str | None = None  # "latency_spike" | "error_wave"
        self.ends_at: float = 0.0
        self.next_incident_at: float = time.monotonic() + 8.0

    def tick(self) -> None:
        now = time.monotonic()
        if self.active_service and now >= self.ends_at:
            self.active_service = None
            self.mode = None
            self.next_incident_at = now + random.uniform(15.0, 25.0)
        elif not self.active_service and now >= self.next_incident_at:
            self.active_service = random.choice(list(SERVICES.keys()))
            self.mode = random.choice(["latency_spike", "error_wave"])
            self.ends_at = now + random.uniform(10.0, 15.0)


def build_event(incident: IncidentState) -> dict:
    service = random.choices(
        population=["/auth", "/payments", "/search"],
        weights=[0.35, 0.25, 0.40],
        k=1,
    )[0]
    cfg = SERVICES[service]
    method, endpoint = random.choice(cfg["endpoints"])
    low, high = cfg["base_latency"]

    latency = random.uniform(low, high)
    status_code = random.choices([200, 201, 400, 404, 500], weights=[0.88, 0.06, 0.03, 0.02, 0.01])[0]

    if service == incident.active_service:
        if incident.mode == "latency_spike" and random.random() < 0.7:
            latency = random.uniform(550.0, 1400.0)
        elif incident.mode == "error_wave" and random.random() < 0.35:
            status_code = random.choice([500, 502, 503])
            latency = random.uniform(150.0, 450.0)

    return {
        "service_name": service,
        "endpoint": endpoint,
        "method": method,
        "status_code": status_code,
        "latency_ms": round(latency, 2),
        "timestamp": datetime.now(UTC).isoformat(),
    }


async def run_simulator(base_url: str, rps: float) -> None:
    ingest_url = f"{base_url.rstrip('/')}/api/v1/ingest"
    incident = IncidentState()
    interval = 1.0 / rps

    sent = 0
    failed = 0
    last_log = time.monotonic()

    limits = httpx.Limits(max_connections=50, max_keepalive_connections=20)
    async with httpx.AsyncClient(timeout=5.0, limits=limits) as client:
        print(f"Simulating ~{rps:.1f} RPS -> {ingest_url} (Ctrl+C to stop)")

        async def send_one(payload: dict) -> None:
            nonlocal sent, failed
            try:
                resp = await client.post(ingest_url, json=payload)
                if resp.status_code < 300:
                    sent += 1
                else:
                    failed += 1
            except httpx.HTTPError:
                failed += 1

        tasks: set[asyncio.Task] = set()
        while True:
            incident.tick()
            task = asyncio.create_task(send_one(build_event(incident)))
            tasks.add(task)
            task.add_done_callback(tasks.discard)

            now = time.monotonic()
            if now - last_log >= 5.0:
                status = (
                    f"{incident.active_service} ({incident.mode})"
                    if incident.active_service
                    else "healthy"
                )
                print(f"[{datetime.now().strftime('%H:%M:%S')}] sent={sent} failed={failed} | state={status}")
                last_log = now

            await asyncio.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseWatch Async Traffic Simulator")
    parser.add_argument("--url", default="http://localhost:8000", help="Backend base URL")
    parser.add_argument("--rps", type=float, default=15.0, help="Target requests per second")
    args = parser.parse_args()

    try:
        asyncio.run(run_simulator(args.url, args.rps))
    except KeyboardInterrupt:
        print("\nSimulator stopped.")


if __name__ == "__main__":
    main()
