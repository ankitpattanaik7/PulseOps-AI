# API reference

Interactive schema: `/docs`; machine-readable schema: `/openapi.json`. Local backend URL: `http://localhost:8000`. Protected routes require `Authorization: Bearer <JWT>`. Register/login use JSON, not an OAuth password-form endpoint.

| Method / path | Access | Behavior |
|---|---|---|
| `POST /api/auth/register` | Public, rate-limited | `{name,email,password}`; password 10–128 chars; configured bootstrap email is admin, other registrations viewer |
| `POST /api/auth/login` | Public, rate-limited | `{email,password}` → bearer token + safe profile |
| `GET/PATCH /api/auth/me` | Authenticated | Read profile / change name |
| `POST /api/auth/logout` | Authenticated | Revoke current server-side session |
| `GET /api/overview` | Viewer | Actual latest metrics + aggregate operational summary |
| `GET /api/services` | Viewer | Four services, configuration and latest observations |
| `POST /api/services/{id}/fault` | Operator | `{fault}`: none/cpu_spike/memory_leak/latency/traffic_spike/crash/error_rate |
| `GET /api/services/{id}/logs` | Viewer | Latest 100 service logs |
| `GET /api/telemetry` | Viewer | `service_id`, `minutes` 1–1440, `limit` 1–2000, `anomalies_only`; chronological bounded rows |
| `POST /api/telemetry` | Operator | Validated real observation; simulation must be disabled |
| `GET /api/predictions` | Viewer | Latest persisted prediction/explanation per service |
| `GET /api/models` | Viewer | Model availability, training provenance, measured metrics |
| `POST /api/models/reload` | Admin | Load locally trained checksum-verified bundle; no arbitrary upload |
| `GET /api/incidents` | Viewer | Severity/status/service/date filters, 1-based `page`, `page_size` ≤100 |
| `POST /api/incidents` | Operator | `{title,service_id,severity}` and captured latest telemetry |
| `GET /api/incidents/{id}` | Viewer | Detail, evidence, timeline and current RCA |
| `PATCH /api/incidents/{id}` | Operator | Status, assignee (or null), notes; resolving requires non-empty notes |
| `GET /api/rca/{service_id}` | Viewer | Hypothesis, evidence, uncertainty, dependencies, logs and history |
| `POST /api/assistant` | Viewer, rate-limited | `{question}` 3–1500 chars → answer, engine, provider and source records |
| `GET/POST /api/remediations` | Viewer / Operator | History / create pending `{service_id,action}` |
| `POST /api/remediations/{id}/approve` | Operator | `{confirmation:"APPROVE <id>"}`; atomic one-time execution |
| `POST /api/remediations/{id}/cancel` | Operator | Cancel pending action |
| `GET /api/analytics` | Viewer | `hours` 1–24; sample-weighted availability and counts |
| `GET /api/export/telemetry.csv` | Viewer | Latest ≤20,000 retained rows; optional service filter |
| `GET /api/users` | Operator | Safe profiles for assignment |
| `PATCH /api/users/{id}/role` | Admin | viewer/operator/admin; cannot change own role |
| `GET /api/settings` | Viewer | Non-secret runtime configuration |
| `GET /api/audit` | Operator | Latest 100 operational audit events |
| `GET /health` | Public | Database reachability and model availability |
| `GET /metrics` | Dedicated bearer token | Prometheus exposition |

## WebSocket

Connect `/ws` from an allowed Origin, then within ten seconds send `{"token":"<JWT>"}` as the first frame. The server validates the session every five seconds and sends `{"type":"telemetry_updated","source":"simulation"}` notices. Fetch REST snapshots on notice. Invalid/expired sessions or disallowed origins close with code 1008. Tokens never appear in the URL.

## Real telemetry input

Disable the simulator before using this endpoint. Send `service_id`, timezone-aware `timestamp` within 60 seconds of now, `cpu`, `memory`, `disk` (0–100), `network` (MB/s), `latency` (ms), `requests` (integer per five seconds), `error_rate` (0–100), and `available` (boolean). Samples must be monotonic and at least four seconds apart; target five-second cadence. Use a separate clean database from the demo. Synthetic models must be independently validated before applying their results to real operations.

## Errors

400-series responses contain `detail`. 401 means sign in again, 403 indicates insufficient role, 404 missing resource, 409 conflicting state/duplicate processing, 422 input failure, 429 rate limit. Unexpected failures return a generic 500 message, with exception details restricted to backend logs. UI mutation errors remain visible; no simulated success response is substituted.
