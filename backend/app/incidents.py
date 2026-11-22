from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .auth import current_user, operator, profile
from .db import get_db
from .models import AuditLog, Incident, IncidentEvent, Service, User, utcnow
from .rca import analyze
from .telemetry import latest, serialize

router = APIRouter(prefix="/api/incidents", tags=["Incidents"], dependencies=[Depends(current_user)])


class CreateIncident(BaseModel):
    title: str = Field(min_length=5, max_length=160)
    service_id: str
    severity: Literal["low", "medium", "high", "critical"]


class UpdateIncident(BaseModel):
    status: Literal["open", "investigating", "resolved"] | None = None
    assigned_to: int | None = None
    resolution_notes: str | None = Field(default=None, max_length=5000)


@router.get("")
def list_incidents(severity: str | None = None, status: str | None = None, service_id: str | None = None, since: datetime | None = None, until: datetime | None = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100), db: Session = Depends(get_db)):
    query = select(Incident)
    for key, value in (("severity", severity), ("status", status), ("service_id", service_id)):
        if value:
            query = query.where(getattr(Incident, key) == value)
    if since:
        query = query.where(Incident.created_at >= since)
    if until:
        query = query.where(Incident.created_at <= until)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(Incident.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [serialize(r) for r in rows], "total": total, "page": page, "page_size": page_size}


@router.post("", status_code=201)
def create_incident(body: CreateIncident, user: User = Depends(operator), db: Session = Depends(get_db)):
    if not db.get(Service, body.service_id):
        raise HTTPException(404, "Service not found")
    point = latest(db, body.service_id)
    incident = Incident(**body.model_dump(), evidence=serialize(point) if point else {})
    db.add(incident)
    db.flush()
    db.add(IncidentEvent(incident_id=incident.id, actor=user.name, message="Incident created manually"))
    db.add(AuditLog(actor=user.email, action="incident.created", details={"incident_id": incident.id}))
    db.commit()
    return serialize(incident)


@router.get("/{incident_id}")
def incident_detail(incident_id: int, db: Session = Depends(get_db)):
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(404, "Incident not found")
    events = db.scalars(select(IncidentEvent).where(IncidentEvent.incident_id == incident_id).order_by(IncidentEvent.timestamp)).all()
    return {**serialize(incident), "timeline": [serialize(e) for e in events], "analysis": analyze(db, incident.service_id)}


@router.patch("/{incident_id}")
def update_incident(incident_id: int, body: UpdateIncident, user: User = Depends(operator), db: Session = Depends(get_db)):
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(404, "Incident not found")
    if body.status == "resolved" and not (body.resolution_notes or incident.resolution_notes).strip():
        raise HTTPException(422, "Resolution notes are required")
    if body.assigned_to is not None and not db.get(User, body.assigned_to):
        raise HTTPException(422, "Assignee not found")
    changes = body.model_dump(exclude_unset=True)
    for key, value in changes.items():
        if key == "assigned_to" or value is not None:
            setattr(incident, key, value)
    if body.status:
        incident.resolved_at = utcnow() if body.status == "resolved" else None
    db.add(IncidentEvent(incident_id=incident.id, actor=user.name, message="Updated: " + "; ".join(f"{k}: {v}" for k, v in changes.items())))
    db.add(AuditLog(actor=user.email, action="incident.updated", details={"incident_id": incident.id, "changes": changes}))
    db.commit()
    return serialize(incident)
