"""Bounded retention for external ingestion: python -m app.maintenance."""
from datetime import timedelta
from sqlalchemy import delete
from .config import get_settings
from .db import SessionLocal
from .models import AuthSession, ServiceLog, Telemetry, utcnow


def prune(db, hours):
    cutoff = utcnow() - timedelta(hours=hours)
    removed = {}
    for cls in (Telemetry, ServiceLog):
        removed[cls.__tablename__] = db.execute(delete(cls).where(cls.timestamp < cutoff).execution_options(synchronize_session=False)).rowcount
    removed["auth_sessions"] = db.execute(delete(AuthSession).where(AuthSession.expires_at < utcnow()).execution_options(synchronize_session=False)).rowcount
    db.commit()
    return removed


if __name__ == "__main__":
    import json
    with SessionLocal() as db:
        print(json.dumps(prune(db, get_settings().telemetry_retention_hours)))
