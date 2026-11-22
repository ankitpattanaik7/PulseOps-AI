# Architecture

PulseOps runs locally as three core containers: a Vite-built React UI served by unprivileged Nginx, one FastAPI process, and PostgreSQL. Native development substitutes SQLite with the same SQLAlchemy models and Alembic migration. There is no paid external service on the critical path.

```mermaid
flowchart LR
  U[React / TanStack Query] -->|REST + bearer JWT| N[Nginx / Vite proxy]
  U <-->|authenticated WebSocket invalidation| N
  N --> API[FastAPI modular monolith]
  SIM[Seeded simulator / ingestion adapter] --> DB[(PostgreSQL)]
  API --> DB
  SIM --> ML[In-process CPU inference]
  ML --> DB
  TRAIN[Offline chronological training] --> ART[Versioned local artifacts]
  ART --> ML
  API --> RAG[TF-IDF retrieval + deterministic answer]
  RAG -. optional .-> LLM[External compatible provider]
  API -. scrape .-> PROM[Prometheus]
  PROM --> GRAF[Grafana]
  API -. optional spans .-> OTEL[OpenTelemetry collector]
```

## Data flow

1. A fixed-seed provider emits a metric vector for each service every five seconds. The initial ten-minute replay is explicitly synthetic, including a payment latency scenario.
2. The persistence layer reads the prior six observations and constructs causal lag/trend features. Loaded models score the current observation and forecast +60-second CPU and memory.
3. SQLAlchemy commits metric values, anomaly scores, calibrated risk, SHAP values, forecasts and model version. No dashboard percentage is generated in the browser.
4. Strong observed degradation or critical model risk opens an incident if that service has no unresolved incident. Captured evidence is immutable in the incident; analysis is separately computed from current records.
5. A WebSocket sends authenticated invalidation notices every five seconds. TanStack Query fetches authoritative REST data. Ten-second polling remains as fallback. Tokens are sent in the first WebSocket frame, not URLs.
6. Operators request and then explicitly approve simulated actions. An atomic database status transition prevents repeated approvals from executing twice. Every change is recorded in the audit log.

## Module boundaries

`auth` owns credentials and sessions; `telemetry` owns providers, storage and retention; `ml` owns training and inference; `incidents` owns investigation state; `rca` reads evidence; `assistant` retrieves facts and never performs actions; `remediation` changes only simulator state; `api` exposes read models and validated infrastructure/configuration commands.

The simulator runs as one controlled asyncio task and performs synchronous CPU/database work through the thread pool. **Use one backend worker and one replica**. Multiple workers would duplicate collection. At larger scale, move collection and inference to an explicitly elected worker or a durable queue before increasing API replicas.

## Memory and retention

Core container limits: PostgreSQL 768 MiB, backend 2 GiB, frontend 128 MiB. Monitoring adds Prometheus 512 MiB, Grafana 256 MiB, collector 192 MiB. Redis is optional and unused. Telemetry/log retention defaults to 24 hours (~69,120 metric rows for four services). It runs each simulator tick. Incident and audit records are retained as history and need a deliberate archival policy for long-lived deployments. CSV is bounded to 20,000 rows. Query endpoints bound row counts; incident lists paginate.

## Supported reality boundary

The simulator and authenticated ingestion endpoint share a persistence contract. Disable simulation before ingesting real data and use a clean database to keep provenance unambiguous. A real collector must supply the defined units at a five-second cadence. The application does not discover Docker hosts, query AWS or perform actual restart/scale actions. Models trained on synthetic data are not validated for arbitrary real telemetry; retrain and validate before any operational use.
