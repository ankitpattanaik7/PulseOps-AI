from sqlalchemy import select
from .models import Incident, Service, ServiceLog
from .telemetry import latest, serialize


def analyze(db, service_id):
    service = db.get(Service, service_id)
    point = latest(db, service_id)
    if not service or not point:
        return {"service_id": service_id, "hypothesis": "Insufficient telemetry", "evidence": [], "confidence": "insufficient", "steps": ["Wait for telemetry collection."], "affected_services": [], "logs": [], "historical_incidents": []}
    evidence, steps = [], []
    hypothesis = "No strong degradation signal in the latest sample"
    severity = "low"
    if not point.available:
        hypothesis = "Service process or container is unavailable"
        evidence.append("Availability probe failed; request throughput is zero.")
        steps += ["Inspect container exit status and recent deployment changes.", "Review startup logs and dependency reachability."]
        severity = "critical"
    elif point.memory > 85:
        hypothesis = "Memory pressure is consistent with a leak or retained workload"
        evidence.append(f"Memory utilization is {point.memory:.1f}%.")
        steps += ["Compare heap snapshots and object retention.", "Check memory limits, cache growth and OOM events."]
        severity = "high"
    elif point.cpu > 80:
        hypothesis = "CPU saturation may be causing request queueing"
        evidence.append(f"CPU utilization is {point.cpu:.1f}% with {point.requests} requests per 5-second interval.")
        steps += ["Profile hot code paths and inspect worker concurrency.", "Compare incoming request rate with replica capacity."]
        severity = "high"
    elif point.error_rate > 5:
        hypothesis = "Application or dependency errors are driving service degradation"
        evidence.append(f"Error rate is {point.error_rate:.2f}%.")
        steps += ["Group error logs by exception and deployment version.", "Check downstream timeouts, connection pools and credentials."]
        severity = "high"
    elif point.latency > 250:
        hypothesis = "Elevated latency is consistent with a slow dependency or queued work"
        evidence.append(f"Observed API latency is {point.latency:.0f} ms.")
        steps += ["Inspect slow traces and database query durations.", "Check downstream response times and connection pool saturation."]
        severity = "medium"
    else:
        evidence.append(f"CPU {point.cpu:.1f}%, memory {point.memory:.1f}%, latency {point.latency:.0f} ms, errors {point.error_rate:.2f}%.")
        steps.append("Continue observing; compare with a longer baseline before acting.")
    dependencies = []
    for dependency in service.dependencies:
        dep_point = latest(db, dependency)
        if dep_point and (not dep_point.available or dep_point.latency > 250 or dep_point.error_rate > 5):
            dependencies.append(dependency)
            evidence.append(f"Dependency {dependency}: latency {dep_point.latency:.0f} ms, errors {dep_point.error_rate:.1f}%.")
    downstream = [s.id for s in db.scalars(select(Service)).all() if service_id in s.dependencies]
    history = db.scalars(select(Incident).where(Incident.service_id == service_id).order_by(Incident.created_at.desc()).limit(5)).all()
    if history:
        evidence.append(f"{len(history)} recent recorded incident(s) affect this service; compare their timelines.")
    logs = db.scalars(select(ServiceLog).where(ServiceLog.service_id == service_id).order_by(ServiceLog.timestamp.desc()).limit(8)).all()
    return {"service_id": service_id, "service_name": service.name, "hypothesis": hypothesis, "severity": severity, "confidence": "moderate" if len(evidence) > 1 and severity != "low" else "limited", "uncertainty": "Correlation is not proof of causation. This analysis uses transparent telemetry rules and dependency relationships; verify with traces and logs.", "evidence": evidence, "steps": steps, "affected_services": [service_id] + downstream, "degraded_dependencies": dependencies, "logs": [serialize(l) for l in logs], "historical_incidents": [{"id": i.id, "title": i.title, "status": i.status} for i in history], "source": point.source, "timestamp": serialize(point)["timestamp"]}
