from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .auth import current_user, operator
from .db import get_db
from .models import AuditLog, Remediation, Service, User, utcnow
from .telemetry import serialize

router = APIRouter(prefix="/api/remediations", tags=["Simulated remediation"], dependencies=[Depends(current_user)])


class RequestAction(BaseModel):
    service_id: str
    action: Literal["restart", "scale", "clear_cache", "rollback"]


class Approval(BaseModel):
    confirmation: str


@router.get("")
def history(db: Session = Depends(get_db)):
    return [serialize(r) for r in db.scalars(select(Remediation).order_by(Remediation.created_at.desc()).limit(100)).all()]


@router.post("", status_code=201)
def request_action(body: RequestAction, user: User = Depends(operator), db: Session = Depends(get_db)):
    if not db.get(Service, body.service_id):
        raise HTTPException(404, "Service not found")
    action = Remediation(**body.model_dump(), requested_by=user.id)
    db.add(action)
    db.flush()
    db.add(AuditLog(actor=user.email, action="remediation.requested", details={"id": action.id, **body.model_dump()}))
    db.commit()
    return {**serialize(action), "required_confirmation": f"APPROVE {action.id}", "scope": "simulation only", "rollback_guidance": "Previous simulator state is captured at execution. Restart/cache clearing are transient; reset the fault scenario to reproduce. Scaling and version changes may be restored by an operator."}


@router.post("/{action_id}/approve")
def approve(action_id: int, body: Approval, user: User = Depends(operator), db: Session = Depends(get_db)):
    action = db.get(Remediation, action_id)
    if not action:
        raise HTTPException(404, "Action not found")
    if body.confirmation != f"APPROVE {action_id}":
        raise HTTPException(422, "Explicit confirmation does not match")
    # Atomic claim prevents concurrent approvals executing twice on either database.
    claimed = db.execute(update(Remediation).where(Remediation.id == action_id, Remediation.status == "pending_approval").values(status="executing"))
    if claimed.rowcount != 1:
        raise HTTPException(409, "Action has already been processed")
    db.refresh(action)
    service = db.get(Service, action.service_id)
    action.previous_state = {"fault": service.fault, "fault_ticks": service.fault_ticks, "replicas": service.replicas, "version": service.version}
    action.approved_by, action.executed_at = user.id, utcnow()
    if action.action == "scale" and service.replicas >= 6:
        action.status, action.result = "failed", "Simulator replica limit (6) reached. No state changed."
    else:
        if action.action in ("restart", "rollback"):
            service.fault, service.fault_ticks = None, 0
        if action.action == "scale":
            service.replicas += 1
        if action.action == "clear_cache":
            if service.fault == "memory_leak":
                service.fault, service.fault_ticks = None, 0
        if action.action == "rollback":
            service.version = "v1.3.9"
        action.status = "succeeded"
        action.result = f"Simulated {action.action} completed. Observe subsequent samples to verify recovery. No real infrastructure was modified."
    db.add(AuditLog(actor=user.email, action="remediation." + action.status, details={"id": action.id, "service_id": action.service_id, "previous_state": action.previous_state}))
    db.commit()
    return serialize(action)


@router.post("/{action_id}/cancel")
def cancel(action_id: int, user: User = Depends(operator), db: Session = Depends(get_db)):
    changed = db.execute(update(Remediation).where(Remediation.id == action_id, Remediation.status == "pending_approval").values(status="cancelled", result="Cancelled by operator before execution"))
    if changed.rowcount != 1:
        raise HTTPException(409, "Action is missing or already processed")
    db.add(AuditLog(actor=user.email, action="remediation.cancelled", details={"id": action_id}))
    db.commit()
    return {"status": "cancelled"}
