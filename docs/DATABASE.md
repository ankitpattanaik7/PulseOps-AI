# Database design

PostgreSQL 16 is the primary deployment database. SQLAlchemy supports a local SQLite development/test adapter, with foreign keys enabled. Run Alembic explicitly before API startup; startup intentionally fails if migrations are missing.

| Table | Purpose / important relationships |
|---|---|
| `users` | Unique normalized email, display name, Argon2 hash, role, creation time |
| `auth_sessions` | JWT `jti`, user FK, expiry, revoked flag; logout revokes the session |
| `services` | Stable service ID, name, environment, dependencies JSON, simulator state, replicas/version |
| `telemetry` | Service FK, UTC observation timestamp, source, eight metrics, inference results and explanation JSON |
| `service_logs` | Service FK, severity, timestamp and bounded message |
| `incidents` | Service FK, severity/status, optional assignee FK, source, captured evidence JSON, resolution and timestamps |
| `incident_events` | Incident FK, actor, immutable event text and timestamp |
| `remediations` | Service FK, requester/approver FKs, action/status, previous state, execution outcome |
| `audit_logs` | Actor, operation, structured details and timestamp |

Indexes cover `(telemetry.service_id, telemetry.timestamp)`, telemetry/log timestamps, user email, session expiry, incident service/severity/status/time, and event/remediation relationships. PostgreSQL and SQLite use the same application validation rules. JSON fields hold small bounded explanations, not arbitrary large payloads.

```mermaid
erDiagram
  USERS ||--o{ AUTH_SESSIONS : owns
  USERS ||--o{ INCIDENTS : assigned
  USERS ||--o{ REMEDIATIONS : requests
  SERVICES ||--o{ TELEMETRY : emits
  SERVICES ||--o{ SERVICE_LOGS : emits
  SERVICES ||--o{ INCIDENTS : affects
  SERVICES ||--o{ REMEDIATIONS : targets
  INCIDENTS ||--o{ INCIDENT_EVENTS : records
```

## Migration discipline

`migrations/versions/0001_initial.py` uses a frozen standalone `schema_v1.py`, so future ORM edits do not mutate the initial revision. Add new Alembic revisions for schema changes. Do not edit the snapshot after deployment. `alembic upgrade head` is executed in the backend entrypoint before Uvicorn. No `create_all()` occurs in API startup.

All timestamps represent UTC and serialize with an offset even on SQLite. Frontend formatting uses the viewer's locale. Five-second requests are counts per interval, CPU/memory/disk and errors are percentages, latency is milliseconds, and network is MB/s.

## Persistence / backup

Compose uses `postgres-data` and `model-artifacts` named volumes. Back up PostgreSQL with `pg_dump` and restore into a compatible database. Save the matching model manifest and artifact checksum. Native SQLite development uses `backend/pulseops.db`, which is ignored by Git. Never commit user data or local `.env` files.

Default retention cleans telemetry and logs every simulator tick and removes expired sessions. In real-ingestion mode, an in-process maintenance task runs once per minute; `python -m app.maintenance` can also prune explicitly. Production archival and partitioning are future work. Incident and audit history do not silently expire.
