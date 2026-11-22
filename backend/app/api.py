import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import Integer, func, select
from sqlalchemy.orm import Session
from .auth import admin, current_user, operator, profile
from .db import get_db
from .models import AuditLog, Incident, Service, ServiceLog, Telemetry, User, utcnow
from .telemetry import latest, persist, serialize
from .ml.data import FAULTS
from .rca import analyze
from .assistant import answer

router = APIRouter(prefix="/api", dependencies=[Depends(current_user)])


def require_service(db, service_id):
    service = db.get(Service, service_id)
    if not service:
        raise HTTPException(404, "Service not found")
    return service


@router.get("/services", tags=["Infrastructure"])
def services(db: Session = Depends(get_db)):
    return [{**serialize(s), "latest": serialize(p) if (p := latest(db, s.id)) else None} for s in db.scalars(select(Service).order_by(Service.id)).all()]


@router.get("/overview", tags=["Analytics"])
def overview(db: Session = Depends(get_db)):
    items = services(db)
    points = [s["latest"] for s in items if s["latest"]]
    active = db.scalar(select(func.count(Incident.id)).where(Incident.status != "resolved"))
    high_risk = sum(p["risk"] in ("High", "Critical") for p in points)
    anomalies = db.scalar(select(func.count(Telemetry.id)).where(Telemetry.is_anomaly.is_(True), Telemetry.timestamp >= utcnow() - timedelta(hours=1)))
    sources = sorted({p["source"] for p in points})
    return {"services": items, "summary": {"services_total": len(items), "services_available": sum(p["available"] for p in points), "active_incidents": active, "high_risk_services": high_risk, "anomalies_last_hour": anomalies, "avg_latency": sum(p["latency"] for p in points) / max(1, len(points)), "requests_per_second": sum(p["requests"] for p in points) / 5}, "source": sources[0] if len(sources) == 1 else "mixed" if sources else "no_data", "sample_interval_seconds": 5, "updated_at": utcnow().isoformat()}


@router.get("/telemetry", tags=["Telemetry"])
def telemetry(service_id: str | None = None, minutes: int = Query(30, ge=1, le=1440), limit: int = Query(500, ge=1, le=2000), anomalies_only: bool = False, db: Session = Depends(get_db)):
    query = select(Telemetry).where(Telemetry.timestamp >= utcnow() - timedelta(minutes=minutes))
    if service_id:
        require_service(db, service_id)
        query = query.where(Telemetry.service_id == service_id)
    if anomalies_only:
        query = query.where(Telemetry.is_anomaly.is_(True))
    rows = db.scalars(query.order_by(Telemetry.timestamp.desc(), Telemetry.id.desc()).limit(limit)).all()
    return {"items": [serialize(r) for r in reversed(rows)], "limit": limit, "truncated": len(rows) == limit}


class FaultRequest(BaseModel):
    fault: Literal["cpu_spike", "memory_leak", "latency", "traffic_spike", "crash", "error_rate", "none"]


@router.post("/services/{service_id}/fault", tags=["Simulator"])
def fault(service_id: str, body: FaultRequest, user: User = Depends(operator), db: Session = Depends(get_db)):
    service = require_service(db, service_id)
    service.fault = None if body.fault == "none" else body.fault
    service.fault_ticks = 0
    db.add(AuditLog(actor=user.email, action="simulation.fault", details={"service_id": service_id, "fault": body.fault}))
    db.commit()
    return {"message": "Scenario updated. Telemetry will change over subsequent 5-second samples.", "service": serialize(service)}


class TelemetryInput(BaseModel):
    service_id: str
    timestamp: datetime
    cpu: float = Field(ge=0, le=100, allow_inf_nan=False)
    memory: float = Field(ge=0, le=100, allow_inf_nan=False)
    disk: float = Field(ge=0, le=100, allow_inf_nan=False)
    network: float = Field(ge=0, le=1000000, allow_inf_nan=False)
    latency: float = Field(ge=0, le=600000, allow_inf_nan=False)
    requests: int = Field(ge=0, le=100000000)
    error_rate: float = Field(ge=0, le=100, allow_inf_nan=False)
    available: bool

    @field_validator("timestamp")
    @classmethod
    def valid_time(cls, value):
        if value.tzinfo is None or abs((utcnow() - value).total_seconds()) > 60:
            raise ValueError("Use a timezone-aware timestamp within 60 seconds of now")
        return value


@router.post("/telemetry", status_code=201, tags=["Telemetry"])
def ingest(body: TelemetryInput, request: Request, user: User = Depends(operator), db: Session = Depends(get_db)):
    from .config import get_settings
    if get_settings().simulator_enabled:
        raise HTTPException(409, "Disable the simulator before ingesting real telemetry to avoid mixing sources")
    service = require_service(db, body.service_id)
    previous = latest(db, body.service_id)
    if previous and (body.timestamp - previous.timestamp.replace(tzinfo=timezone.utc)).total_seconds() < 4:
        raise HTTPException(409, "Samples must be monotonic and at least 4 seconds apart; target cadence is 5 seconds")
    values = body.model_dump(exclude={"service_id", "timestamp"})
    point = persist(db, service, values, request.app.state.models, timestamp=body.timestamp, source="ingested")
    db.commit()
    return serialize(point)


@router.get("/services/{service_id}/logs", tags=["Telemetry"])
def logs(service_id: str, db: Session = Depends(get_db)):
    require_service(db, service_id)
    return [serialize(l) for l in db.scalars(select(ServiceLog).where(ServiceLog.service_id == service_id).order_by(ServiceLog.timestamp.desc()).limit(100)).all()]


@router.get("/rca/{service_id}", tags=["Root cause analysis"])
def rca(service_id: str, db: Session = Depends(get_db)):
    require_service(db, service_id)
    return analyze(db, service_id)


@router.get("/models", tags=["Machine learning"])
def models(request: Request):
    return {"status": "ready" if request.app.state.models.bundle else "unavailable", "manifest": request.app.state.models.manifest, "training": "Offline: python -m app.ml.train"}


@router.post("/models/reload", tags=["Machine learning"])
def reload_models(request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    from .ml.inference import ModelEngine
    fresh = ModelEngine(request.app.state.models.directory)
    if not fresh.load():
        raise HTTPException(409, "Train models offline before loading")
    request.app.state.models = fresh
    db.add(AuditLog(actor=user.email, action="models.reloaded", details={"version": fresh.manifest["version"]}))
    db.commit()
    return {"version": fresh.manifest["version"], "status": "ready"}


@router.get("/predictions", tags=["Machine learning"])
def predictions(db: Session = Depends(get_db)):
    result = []
    for service in db.scalars(select(Service)).all():
        p = latest(db, service.id)
        if p:
            result.append({"service_id": service.id, "name": service.name, **serialize(p)})
    return sorted(result, key=lambda p: p["failure_probability"] or 0, reverse=True)


class AssistantInput(BaseModel):
    question: str = Field(min_length=3, max_length=1500)


@router.post("/assistant", tags=["AI assistant"])
def assistant(body: AssistantInput, db: Session = Depends(get_db)):
    return answer(db, body.question)


@router.get("/analytics", tags=["Analytics"])
def analytics(hours: int = Query(1, ge=1, le=24), db: Session = Depends(get_db)):
    cutoff = utcnow() - timedelta(hours=hours)
    rows = db.execute(select(Telemetry.service_id, func.count(Telemetry.id), func.avg(Telemetry.cpu), func.avg(Telemetry.memory), func.avg(Telemetry.latency), func.avg(Telemetry.available.cast(Integer)), func.sum(Telemetry.is_anomaly.cast(Integer))).where(Telemetry.timestamp >= cutoff).group_by(Telemetry.service_id)).all()
    incident_counts = db.execute(select(Incident.severity, func.count(Incident.id)).where(Incident.created_at >= cutoff).group_by(Incident.severity)).all()
    return {"hours": hours, "services": [{"service_id": r[0], "samples": r[1], "cpu": r[2], "memory": r[3], "latency": r[4], "availability": r[5] * 100, "anomalies": r[6]} for r in rows], "incidents_by_severity": [{"severity": r[0], "count": r[1]} for r in incident_counts], "availability_definition": "Sample-weighted availability during the selected observed window, not a production SLA."}


@router.get("/export/telemetry.csv", tags=["Analytics"])
def export(service_id: str | None = None, db: Session = Depends(get_db)):
    query = select(Telemetry)
    if service_id:
        query = query.where(Telemetry.service_id == service_id)
    rows = db.scalars(query.order_by(Telemetry.timestamp.desc()).limit(20000)).all()
    stream = io.StringIO()
    columns = ["timestamp", "service_id", "source", "cpu", "memory", "disk", "network", "latency", "requests", "error_rate", "available", "anomaly_score", "is_anomaly", "failure_probability", "risk"]
    writer = csv.DictWriter(stream, fieldnames=columns)
    writer.writeheader()
    for row in rows:
        data = serialize(row)
        writer.writerow({key: data[key] for key in columns})
    return Response(stream.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="pulseops-telemetry.csv"'})


@router.get("/users", tags=["Users"])
def users(user: User = Depends(operator), db: Session = Depends(get_db)):
    return [profile(u) for u in db.scalars(select(User).order_by(User.name).limit(200)).all()]


class RoleUpdate(BaseModel):
    role: Literal["viewer", "operator", "admin"]


@router.patch("/users/{user_id}/role", tags=["Users"])
def role(user_id: int, body: RoleUpdate, user: User = Depends(admin), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "User not found")
    if target.id == user.id:
        raise HTTPException(409, "You cannot change your own role")
    target.role = body.role
    db.add(AuditLog(actor=user.email, action="user.role_changed", details={"user_id": user_id, "role": body.role}))
    db.commit()
    return profile(target)


@router.get("/audit", tags=["Audit"])
def audit(user: User = Depends(operator), db: Session = Depends(get_db)):
    return [serialize(row) for row in db.scalars(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(100)).all()]


@router.get("/settings", tags=["Settings"])
def settings_info():
    from .config import get_settings
    s = get_settings()
    return {"simulator_enabled": s.simulator_enabled, "sample_interval_seconds": s.simulator_interval_seconds, "retention_hours": s.telemetry_retention_hours, "assistant_engine": "external provider with local fallback" if s.llm_api_key and s.llm_base_url and s.llm_model else "deterministic_rag", "database": "PostgreSQL" if s.database_url.startswith("postgresql") else "SQLite development", "otel_enabled": s.otel_enabled, "environment": "local", "prediction_horizon_seconds": 60}
