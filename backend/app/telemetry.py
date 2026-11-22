"""Telemetry adapter, database persistence, seeded simulation, bounded retention."""
from datetime import timedelta, timezone
from typing import Protocol
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from .models import AuditLog, AuthSession, Incident, IncidentEvent, Service, ServiceLog, Telemetry, utcnow
from .ml.data import METRICS, SERVICE_IDS, sample

SERVICE_INFO = [
    ("authentication", "Authentication Service", "Identity, access tokens and session validation", []),
    ("payments", "Payment Service", "Payment authorization and transaction processing", ["authentication"]),
    ("orders", "Order Management", "Order orchestration and checkout workflows", ["payments", "inventory", "authentication"]),
    ("inventory", "Inventory Service", "Stock availability and reservation management", []),
]


class TelemetryProvider(Protocol):
    def collect(self, service: Service) -> dict: ...


class SimulatorProvider:
    def collect(self, service):
        index = SERVICE_IDS.index(service.id)
        return sample(index, service.tick, service.fault, min(1, service.fault_ticks / 20))


def metric_values(point):
    return {key: getattr(point, key) for key in METRICS}


def serialize(row):
    from datetime import datetime, timezone
    result = {}
    for col in row.__table__.columns:
        value = getattr(row, col.name)
        if isinstance(value, datetime):
            value = value.replace(tzinfo=timezone.utc).isoformat()
        result[col.name] = value
    return result


def latest(db, service_id):
    return db.scalar(select(Telemetry).where(Telemetry.service_id == service_id).order_by(Telemetry.timestamp.desc(), Telemetry.id.desc()).limit(1))


def persist(db, service, values, models, timestamp=None, source="simulation", create_incident=True):
    recent = list(reversed(db.scalars(select(Telemetry).where(Telemetry.service_id == service.id).order_by(Telemetry.timestamp.desc(), Telemetry.id.desc()).limit(6)).all()))
    observed_at = timestamp or utcnow()
    timestamps = [p.timestamp.replace(tzinfo=timezone.utc) for p in recent] + [observed_at.replace(tzinfo=timezone.utc)]
    compatible = all(p.source == source for p in recent) and all(4 <= (b - a).total_seconds() <= 8 for a, b in zip(timestamps, timestamps[1:]))
    inference = models.predict([metric_values(p) for p in recent] + [values]) if compatible else {"explanation": {"data_quality": "Insufficient contiguous samples at the trained 5-second cadence; inference withheld."}}
    point = Telemetry(service_id=service.id, timestamp=observed_at, source=source, **values, **inference)
    db.add(point)
    db.flush()
    if create_incident and (not point.available or point.error_rate >= 8 or point.failure_probability is not None and point.failure_probability >= .8):
        existing = db.scalar(select(Incident).where(Incident.service_id == service.id, Incident.status != "resolved"))
        if not existing:
            severity = "critical" if not point.available or point.error_rate >= 20 else "high"
            incident = Incident(title=f"{'Service unavailable' if not point.available else 'Degradation warning'} · {service.name}", service_id=service.id, severity=severity, source="telemetry", created_at=point.timestamp, evidence={"telemetry_id": point.id, "source": source, **values, "failure_probability": point.failure_probability})
            db.add(incident)
            db.flush()
            db.add(IncidentEvent(incident_id=incident.id, actor="Detection engine", message="Incident opened from observed telemetry. Predictions are synthetic demonstration estimates.", timestamp=point.timestamp))
    if service.fault or not point.available or point.error_rate > 5:
        db.add(ServiceLog(service_id=service.id, timestamp=point.timestamp, level="ERROR" if point.error_rate > 8 else "WARN", message=f"[{source}] latency={point.latency:.0f}ms errors={point.error_rate:.1f}% cpu={point.cpu:.0f}% memory={point.memory:.0f}% available={point.available}"))
    return point


def seed_services(db: Session, models):
    if db.scalar(select(Service.id).limit(1)):
        return
    for sid, name, description, dependencies in SERVICE_INFO:
        db.add(Service(id=sid, name=name, description=description, dependencies=dependencies))
    db.flush()
    now = utcnow()
    for service in db.scalars(select(Service)).all():
        index = SERVICE_IDS.index(service.id)
        for tick in range(120):
            fault = "latency" if service.id == "payments" and tick >= 90 else None
            values = sample(index, tick, fault, (tick - 90) / 30 if fault else 0)
            persist(db, service, values, models, timestamp=now - timedelta(seconds=(119 - tick) * 5))
        service.tick = 120
        if service.id == "payments":
            service.fault, service.fault_ticks = "latency", 30
    db.add(AuditLog(actor="System", action="simulation.seeded", details={"seed": 42, "scenario": "Payment latency ramp", "samples_per_service": 120}))
    # Replay computation may take seconds on a laptop. Anchor the replay to completion
    # so the first live sample follows the final historical sample at the correct cadence.
    shift = utcnow() - now
    for cls, field in ((Telemetry, "timestamp"), (ServiceLog, "timestamp"), (Incident, "created_at"), (IncidentEvent, "timestamp")):
        for record in db.scalars(select(cls)).all():
            setattr(record, field, getattr(record, field) + shift)
    db.commit()


def simulation_tick(db: Session, models, retention_hours: int, timestamp=None):
    provider = SimulatorProvider()
    for service in db.scalars(select(Service)).all():
        service.tick += 1
        if service.fault:
            service.fault_ticks += 1
        values = provider.collect(service)
        # Model simulated scaling as load spread over replicas.
        values["cpu"] = round(min(100, values["cpu"] * 2 / max(1, service.replicas)), 2)
        persist(db, service, values, models, timestamp=timestamp)
    cutoff = utcnow() - timedelta(hours=retention_hours)
    for cls in (Telemetry, ServiceLog):
        db.execute(delete(cls).where(cls.timestamp < cutoff).execution_options(synchronize_session=False))
    db.execute(delete(AuthSession).where(AuthSession.expires_at < utcnow()).execution_options(synchronize_session=False))
    db.commit()
