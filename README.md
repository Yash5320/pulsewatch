# PulseWatch — Real-Time API Observability & Alerting Platform

PulseWatch is a full-stack, real-time API telemetry, anomaly alerting, and observability platform. It ingests high-frequency microservice events, computes sub-second sliding-window SLIs (RPS, p50/p95/p99 latency, 5xx error rate) in Redis, batches durable writes to PostgreSQL, and streams live dashboards over WebSockets.

---

## Architecture

```mermaid
flowchart LR
    Sim[Traffic Simulator / Services] -->|POST /api/v1/ingest| API[FastAPI + Pydantic v2]
    API -->|1. Hot Path: ZSET Pipeline| Redis[(Redis 7)]
    API -->|2. Cold Path: Bounded Queue| Batch[Async BatchWriter]
    Batch -->|Bulk INSERT 1s / 100 rows| PG[(PostgreSQL 16)]

    Redis -->|1s Tick Loop| Engine[Metrics & Alert Engine]
    Engine -->|SET NX EX Cooldown + Logs| PG
    Engine -->|Publish Snapshot| PubSub[Redis Pub/Sub]
    PubSub -->|WS /ws/metrics| UI[Next.js + Recharts Dashboard]
    UI -->|GET /history & /alerts| API
```

### Key Engineering Decisions & Trade-offs

| Decision | Why We Chose It | Trade-off Acknowledged |
| :--- | :--- | :--- |
| **Redis `ZSET` Sliding Window vs. SQL Queries** | Real-time `p95` and RPS calculations run in RAM (`O(log N)` writes + single-round-trip pipelines) instead of scanning PostgreSQL every second. | Raw `ZSET` sorting on read grows as $O(N \log N)$ at very high RPS; scaling past ~10k RPS would swap raw samples for 1s `TDIGEST` / HDR histogram buckets. |
| **Bounded `asyncio.Queue` + Batch `INSERT`s** | Flushes up to 100 rows or every 1.0s inside one SQLAlchemy Core bulk transaction, cutting DB round-trips and WAL overhead while enforcing backpressure (`maxsize=10,000`). | Up to ~1s of un-flushed in-memory events could be lost on an ungraceful `SIGKILL` (mitigated on clean shutdown; replaceable with Kafka/Redis Streams). |
| **Composite & Partial Postgres Indexes** | `(service_name, timestamp DESC)` and `(timestamp DESC)` serve time-range queries via index scans; a partial index `WHERE status_code >= 500` keeps error lookups ~20x smaller in memory. | Minor write amplification on `INSERT`, absorbed by batching. |
| **WebSockets + Redis Pub/Sub** | Eliminates polling overhead and decouples metric aggregation from WebSocket connections so multiple Uvicorn workers fan out identically. | Slight operational complexity of managing reconnect backoff on the client. |
| **Atomic Alert Cooldowns (`SET NX EX`)** | Prevents alert storms during sustained incidents and enforces a minimum sample threshold (`>= 5` requests) to eliminate false-positive flapping. | Alerts during the 30s cooldown window are intentionally suppressed. |

---

## Tech Stack

- **Backend:** Python 3.12, FastAPI (async), Pydantic v2, WebSockets, Uvicorn
- **Streaming & Cache:** Redis 7 (`ZSET` sliding windows, Pub/Sub fan-out, atomic cooldown locks)
- **Database:** PostgreSQL 16, SQLAlchemy 2.0 (async), `asyncpg`, `date_bin` + `percentile_cont(0.95)`
- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS, Recharts, Lucide Icons
- **Testing, Linting & CI/CD:** `pytest`, `pytest-asyncio`, `ruff`, `Locust`, Docker, GitHub Actions

---

## Benchmarks (Locust)

Measured locally against FastAPI (`uvicorn --workers 2`), Redis 7, and PostgreSQL 16 (`50` concurrent users, 10:1 ingest-to-read ratio):

| Endpoint | Throughput | Failure Rate | p50 Latency | p95 Latency | p99 Latency |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `POST /api/v1/ingest` | **619.2 req/s** | 0.00% | 15 ms | **71 ms** | 110 ms |
| `GET /api/v1/metrics/live` | **57.4 req/s** | 0.00% | 40 ms | 150 ms | 210 ms |
| **Aggregated** | **676.7 req/s** | **0.00%** | **17 ms** | **79 ms** | **130 ms** |

---

## API Reference

| Method / Protocol | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/ingest` | Ingest a telemetry event (`202 Accepted`) |
| `GET` | `/api/v1/metrics/live` | Current 60s sliding-window SLIs (global + per-service) |
| `GET` | `/api/v1/metrics/history` | Time-bucketed historical latency/RPS from Postgres (`minutes`, `bucket_sec`, `service_name`) |
| `GET` | `/api/v1/alerts` | Recent anomaly alert logs (`limit`, `service_name`) |
| `WS` | `/ws/metrics` | Live 1-second metrics & alert stream |
| `GET` | `/health` | Postgres + Redis readiness check |

---

## Local Quick Start

### 1. Start Infrastructure (PostgreSQL + Redis)
```bash
docker compose up -d
```

### 2. Configure Environment
Create `.env` at the repository root:
```env
DATABASE_URL=postgresql+asyncpg://pulsewatch:pulsewatch_dev@localhost:5432/pulsewatch
REDIS_URL=redis://localhost:6379/0
CORS_ORIGINS=http://localhost:3000
```

### 3. Start the Backend API
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt

cd backend
uvicorn app.main:app --reload
```

### 4. Start the Traffic Simulator (Terminal 2)
Generates continuous traffic across `/auth`, `/payments`, and `/search` with periodic latency spikes and 5xx waves:
```bash
source .venv/bin/activate
python scripts/traffic_simulator.py --rps 15
```

### 5. Start the Next.js Dashboard (Terminal 3)
Create `frontend/.env.local`:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws/metrics
```

Then run:
```bash
cd frontend
npm install
npm run dev
```

Open **[http://localhost:3000](http://localhost:3000)** to view the live dashboard.

---

## Testing, Linting & Load Testing

```bash
# Backend lint + integration tests
cd backend
ruff check .
pytest -v

# Frontend lint + production build check
cd ../frontend
npm run lint && npm run build

# Locust headless load test (with uvicorn running)
cd ..
locust -f scripts/locustfile.py --host http://localhost:8000 --headless -u 50 -r 10 -t 20s
```
