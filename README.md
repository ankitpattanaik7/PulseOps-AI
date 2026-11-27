# PulseOps AI

**Predict. Prevent. Resolve.**

A local-first infrastructure monitoring and incident-management application with real CPU-trained machine learning. React + FastAPI + PostgreSQL, delivered as a resource-bounded Docker Compose stack. No AWS account, GPU, external LLM or paid API is required.

**Live demo:** [https://pulse-ops-ai-one.vercel.app](https://pulse-ops-ai-one.vercel.app/)

> Telemetry is simulated by default. All model evaluation is measured on held-out synthetic sequences. This is a portfolio/demo system, not evidence of reliable production failure prediction. See [ML methodology](docs/ML_METHODOLOGY.md) and [development status](DEVELOPMENT_STATUS.md) for tested functionality and current limits.

![PulseOps AI running against persisted local simulation telemetry](docs/images/overview.png)

**Verified locally:** 22 backend/ML tests (89% measured coverage), 6 frontend tests, 2 real-browser workflows, production frontend build, migrations, offline training and live API checks. Docker Desktop, PostgreSQL, kubectl and Minikube were unavailable on the development machine, so container/cluster runtime checks remain unverified. Full evidence: [verification record](docs/VERIFICATION.md).

## What is implemented

- Eleven routed, responsive pages with a dark/light interface: overview, infrastructure, live monitoring, predictions, anomalies, incidents, root cause, assistant, models, analytics and settings.
- Four reproducible simulated services with CPU, memory, disk, network, latency, throughput, errors and availability. Inject CPU spikes, memory leaks, traffic, latency, errors or crashes.
- Persisted Isolation Forest anomaly scores, calibrated XGBoost failure probabilities at a **60-second horizon**, native exact TreeSHAP contributions, and CPU/memory forecasts with empirical intervals.
- Argon2 password hashing, JWT sessions with server-side revocation, viewer/operator/admin roles, protected REST and WebSocket routes, rate limiting and input validation.
- Incident creation, filters, assignment, evidence snapshots, investigation timelines, reopening and resolution notes.
- Transparent root-cause hypotheses using telemetry, logs, dependency paths and previous incidents. Correlation is explicitly distinguished from causation.
- TF-IDF/cosine retrieval over live records, incidents and technical runbooks. A useful deterministic assistant works locally; an optional compatible external chat-completions provider can be configured.
- Request/approve/execute/cancel simulated remediations with permission checks, atomic duplicate-execution prevention, captured previous state, failure handling and audit history.
- CSV exports, Prometheus metrics, provisioned Grafana dashboard, optional OpenTelemetry collector, optional Kubernetes manifests and CI.

## Free hosted deployment

For a $0 portfolio demo URL, deploy the React UI on Vercel Hobby, the FastAPI API on Render Free, and use Neon Free PostgreSQL for persistent data. The Render API sleeps when idle, so the first visit may take about a minute to wake. Free hosting is subject to provider quotas and is not an uptime guarantee. Follow the [free deployment guide](docs/DEPLOY_RENDER.md). The complete local Docker Compose setup below remains available without hosted accounts.

## Quick start — Docker Compose (primary)

Prerequisites: Docker Desktop with its WSL2 engine running, Docker Compose v2, and PowerShell. Reserve roughly 4–6 GB for Docker Desktop. Core service limits total about 2.9 GB; enabling monitoring adds about 1 GB. Actual consumption depends on workload.

Run from the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1 -AdminEmail "you@example.com"
docker compose --profile core up -d --build --wait --wait-timeout 240
```

The setup script generates random secrets in ignored `.env`, preserving an existing file. On first build, dependencies download and three models train offline in the backend image. The PostgreSQL container becomes healthy before migrations and API startup. Model artifacts and database records have named volumes.

Open **http://localhost:8080**. Choose **Create account**, register the email passed to setup, and choose a password of at least 10 characters. That exact configured email receives administrator access; other new accounts are viewers. Administrators can grant operator access in Settings. There is no embedded default password. Disable registration after provisioning if exposing the app beyond a local machine.

| Endpoint | URL |
|---|---|
| Application | http://localhost:8080 |
| Backend health | http://localhost:8000/health |
| Swagger API documentation | http://localhost:8000/docs |
| OpenAPI schema | http://localhost:8000/openapi.json |

```powershell
docker compose --profile core ps
docker compose --profile core logs -f backend
docker compose --profile core down
```

`down` preserves volumes. Do not use `down -v` unless you intend to erase the database and saved models.

## Native Windows development (without Docker)

Use Python 3.12 or 3.13 and Node.js 22. This mode uses SQLite for local development; Compose uses PostgreSQL. Run each server in its own terminal.

```powershell
# Repository root — one-time setup
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1 -AdminEmail "you@example.com"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd frontend
npm.cmd ci
cd ..\backend
..\.venv\Scripts\python.exe -m app.ml.train
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal at the root:

```powershell
cd frontend
npm.cmd run dev
```

Open **http://localhost:5173** and register your configured administrator email. Vite proxies API calls and WebSocket connections to port 8000. The root `.env` is read by the backend; no secrets are placed in Vite environment variables. Keep one backend worker because the simulator runs inside the API process.

After the one-time dependency installation and training, you can start both local servers with one command instead:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1
# Stop only the server processes launched by this script:
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/stop-local.ps1
```

The launcher applies migrations, checks both HTTP endpoints, logs to ignored `.dist/`, and refuses occupied ports. It does not install software or overwrite existing configuration. `backend/requirements-lock.txt` records the full Windows environment used for verification; the platform-neutral `requirements.txt` is the primary dependency manifest.

To use an installed PostgreSQL instance in native mode, set `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/pulseops` in `.env` and rerun migrations. Use URL-encoded credentials if the password contains reserved URI characters. The setup script's generated hexadecimal password is safe in the Compose URI.

## Demonstration workflow

1. The initial replay contains ten minutes of synthetic observations and a payment latency ramp. Inspect the overview and AI Predictions.
2. Open Infrastructure → Manage a service → choose a fault → Apply scenario. Faults ramp over approximately 100 seconds with five-second samples.
3. Watch Live Monitoring, Anomaly Detection, logs and updated risk estimates. A crash, elevated errors or high predicted risk opens an incident if one is not already unresolved for that service.
4. Open the incident, assign it, start investigation and review current root-cause hypotheses alongside captured evidence.
5. Ask the assistant why the payment service is slow. Inspect retrieved source records. Without provider credentials it explicitly uses the local fallback engine.
6. Request a simulated restart in Infrastructure. Nothing executes until an operator types the displayed `APPROVE <id>` confirmation. Review execution history and new samples, then document and resolve the incident.
7. Inspect model provenance and actual metrics in Model Management; export retained telemetry from Analytics.

## Training and artifact lifecycle

```powershell
cd backend
..\.venv\Scripts\python.exe -m app.ml.train --steps 3000 --output artifacts
```

Training writes an immutable versioned Joblib bundle, checksum manifest, generated CSV and `evaluation.json`. The manifest is replaced atomically after the bundle is complete. Use **Reload artifacts** as an administrator or restart the backend. Only load artifacts produced by trusted local training; Joblib is a Python serialization format and is not safe for untrusted uploads. There is deliberately no arbitrary model-upload API.

For Compose retraining:

```powershell
docker compose --profile core run --rm --no-deps backend python -m app.ml.train --output /app/artifacts
docker compose --profile core restart backend
```

The persisted model volume survives image rebuilds. Retraining is explicit. Inference uses two XGBoost threads; no GPU is used. [ML methodology](docs/ML_METHODOLOGY.md) documents targets, temporal splits, calibration, attribution units and limitations.

## Optional monitoring

```powershell
docker compose --profile core --profile monitoring up -d --wait
```

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000; user `pulseops`, password is the generated `GRAFANA_PASSWORD` in your local `.env`.
- Dashboard: **PulseOps AI → PulseOps AI · Simulated infrastructure**.
- `/metrics` requires the dedicated bearer token generated in `.env`; Prometheus receives it internally.
- Set `OTEL_ENABLED=true` in `.env` and recreate the backend to send HTTP spans to the collector. The collector's bounded debug exporter writes traces to its logs; persistent trace search is not included.
- Redis is an unused extension point in profile `optional`. Do not start it for the core application.

## Optional external assistant

In `.env`, set `LLM_BASE_URL` to a trusted provider's compatible API base (including `/v1` where required), `LLM_API_KEY` and `LLM_MODEL`. Restart the backend. The backend sends only the question and retrieved records. This may disclose operational context to that provider and may incur provider costs; leave these fields empty for entirely local essential functionality. Provider failures fall back to local retrieval, and the response identifies the engine used. Credentials are never returned to the frontend.

## Tests and verification

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
cd ..\frontend
npm.cmd test
npm.cmd run build
```

Backend tests migrate an isolated temporary database, train their own test artifacts and exercise authentication, permissions, inference, telemetry, incidents, retrieval, remediation, retention and WebSocket authentication. Frontend tests cover authentication, error behavior, provider provenance and accessible approval controls.

For the live API smoke test (servers running), from the root:

```powershell
python scripts/smoke.py
```

It creates a unique local viewer, checks authenticated real API data and revokes its token. The account remains in the database as verification history.

Browser workflow tests use Playwright with installed Microsoft Edge:

```powershell
cd frontend
# Set E2E_EMAIL and E2E_PASSWORD in this terminal to your local operator/admin account.
npm.cmd run test:e2e
```

No account credentials are committed. Missing E2E credentials cause an explicitly reported skip, not a passing workflow. On systems without Edge, install a Playwright Chromium browser and remove the `channel: 'msedge'` setting. CI executes backend tests, frontend tests/build and a PostgreSQL Compose smoke job; the workflow is included but its remote execution is not implied by a local test run.

## Repository map

```text
backend/
  app/
    auth.py             Argon2, JWT sessions and role dependencies
    api.py              Infrastructure, telemetry, analytics and model routes
    telemetry.py        Adapter, simulator, persistence and retention
    incidents.py        Incident workflow and event history
    rca.py              Explainable correlation rules
    assistant.py        Local RAG + optional provider
    remediation.py      Requested/approved simulated operations
    ml/                 Synthetic data, offline training, inference
    models.py           SQLAlchemy relational schema
    main.py             Lifespan, WebSocket, health and instrumentation
  migrations/           Alembic revisions and frozen initial schema
  tests/                API/database/auth/ML integration tests
  artifacts/            Local trained artifacts + evaluation results
frontend/
  src/components/       Layout, charts, shared UI and shadcn-style primitives
  src/pages/            Eleven API-connected product pages + login
  src/lib/              Typed API, authentication and domain contracts
  src/test/             Vitest component/API tests
  e2e/                  Playwright operator journey
infra/
  monitoring/           Prometheus, Grafana, OpenTelemetry
  k8s/                  Optional Minikube deployment resources
docs/                   Architecture, database, API, ML and deployment docs
scripts/                Secret setup and live smoke verification
.github/workflows/      Test/build/Compose CI
compose.yaml            core / monitoring / optional profiles
DEVELOPMENT_STATUS.md   Verified state, limitations and exact next steps
```

## Further documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Database](docs/DATABASE.md)
- [API](docs/API.md)
- [ML methodology](docs/ML_METHODOLOGY.md)
- [Minikube](docs/MINIKUBE.md)
- [Optional AWS design](docs/AWS_OPTIONAL.md)
- [Security and operational boundaries](docs/SECURITY.md)
- [Verification record](docs/VERIFICATION.md)
- [Free Vercel + Render + Neon deployment](docs/DEPLOY_RENDER.md)

This implementation is intentionally a modular monolith. Multi-tenant isolation, production SSO, email delivery, real cloud agents, a durable distributed job queue, production incident paging and autonomous real-infrastructure changes are outside its present scope.
