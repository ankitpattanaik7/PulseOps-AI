# PulseOps AI — development status

Updated 2026-11-22 (Asia/Calcutta). The local application is implemented and verified. Container and cluster runtime validation remain environment-dependent; do not claim the entire Docker-based definition of done has passed.

## Completed

- React/TypeScript/Vite application with eleven routed pages, responsive dark/light UI, accessible dialogs, real API integration, WebSocket refresh and polling fallback.
- FastAPI modular backend, PostgreSQL SQLAlchemy integration, SQLite development adapter, explicit Alembic migration, indexed relational schema and generated OpenAPI reference.
- Registration/login/logout, Argon2, JWT revocation, protected routes, viewer/operator/admin permissions, profiles and user administration.
- Reproducible four-service simulator, six fault scenarios, persisted telemetry/logs, bounded retention, external ingestion contract and cadence/source checks before inference.
- Offline Isolation Forest, calibrated XGBoost classification, XGBoost CPU/memory forecasting, chronological purged partitions, actual evaluation metrics and exact native TreeSHAP.
- Incident lifecycle, assignment, evidence snapshots, correlation-based RCA, deterministic TF-IDF RAG assistant and optional external provider with tested failure fallback.
- Human-approved simulated remediation, atomic duplicate prevention, execution history, failure/cancellation handling and audit records.
- Analytics, CSV export, model provenance/history, Prometheus endpoint, Grafana provisioning and optional OTel configuration.
- Dockerfiles/Compose core-monitoring-optional profiles, Kubernetes/Minikube manifests, GitHub Actions CI, optional AWS design and full documentation.
- Native Windows start/stop scripts with ownership checks, hidden processes, migration step, HTTP readiness and ignored logs.

## Actual verification

| Check | Result |
|---|---|
| Python dependencies | Installed; `pip check` reports no broken requirements |
| Offline training | Completed; 11,928 usable synthetic rows; persisted bundle + manifest + dataset + evaluation |
| Alembic migration | Executed successfully on SQLite; migration head `0001` |
| Backend/ML tests | 22 passed; 89% statement coverage; JUnit file `.dist/backend-tests.xml` |
| Frontend component/API tests | 6 passed |
| TypeScript + Vite production build | Passed on final frontend source |
| Playwright / installed Edge | 2 passed, 0 skipped; all eleven pages + operator workflow + mobile navigation |
| Live API smoke | Health, registration, auth dashboard, model inference, assistant fallback, analytics and logout passed |
| Native launcher | Backend and frontend returned HTTP 200; models ready; local `.env` metrics token accepted; stop script verified both ports stopped |
| Visual review | Actual dark/light desktop and mobile screenshots reviewed; contrast/table/drawer issues corrected |
| Deployment configuration | 10 YAML files parsed; 23 PostgreSQL schema/index statements compiled without a server |

Test warnings: Starlette uses an AnyIO deprecated alias; scikit-learn/SciPy emits an unused `iprint` solver-option warning. They did not fail tests or training. No warning is hidden as a successful external deployment.

## Measured synthetic holdout

Artifact version `20261122T063027Z`; untouched test partition: 2,112 observations.

- Failure prediction: precision 0.9559, recall 0.9291, F1 0.9423, accuracy 0.9635, ROC-AUC 0.9548, PR-AUC 0.9524, FPR 0.0202, Brier 0.0365.
- Isolation Forest: precision 0.9165, recall 0.8811, F1 0.8985, ROC-AUC 0.9635, FPR 0.0375.
- CPU forecast: MAE 6.5612 percentage points; empirical interval test coverage 87.31%.
- Memory forecast: MAE 2.3166 percentage points; empirical interval test coverage 91.57%.

These are measurements on the same synthetic generator family, not real-world reliability claims. The failure target includes persistence of already-degraded conditions.

## Remaining limitations / next steps

1. Docker Desktop and PostgreSQL executables are absent. Install/start Docker Desktop with WSL2, then run `docker compose --profile core up -d --build --wait --wait-timeout 240` at the root. Verify `/health`, login and `python scripts/smoke.py` against PostgreSQL. Do not rebuild the source implementation.
2. Optional Prometheus/Grafana/collector images and Kubernetes manifests were not started here. Once Docker is available, enable `--profile monitoring`; follow `docs/MINIKUBE.md` only if demonstrating Kubernetes.
3. GitHub Actions is defined but has not executed on a remote repository. No AWS deployment was attempted or required.
4. External LLM success path requires a provider account/key and has not been called. Local RAG and provider-failure fallback work without it.
5. This is a single-workspace portfolio application. Production SSO/MFA/email verification, real infrastructure agents/actions, distributed collection ownership and production forecasting validation are out of scope.

## Start / resume

Dependencies and trained artifacts already exist in this workspace. Verification servers were stopped after testing; start from the root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1
```

Visit http://localhost:5173 and register `admin@pulseops.local` (the generated local bootstrap setting), choosing your own password. The main database is `backend/pulseops.db`; automated browser QA used the separate ignored `.dist/live-qa.db` with credentials only in ignored `.env.e2e`. No user password was embedded in source.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/stop-local.ps1
```

Before resuming changes, inspect existing files and this status. Do not reinstall dependencies or retrain models unless inputs change. Full installation commands, structure and URLs are in README.md.
