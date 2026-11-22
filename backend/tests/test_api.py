from datetime import timedelta, timezone
import os
import secrets
from sqlalchemy import func, select
from app.db import SessionLocal
from app.models import AuditLog, Service, Telemetry, User, utcnow
from app.main import app
from app.telemetry import latest, simulation_tick


def test_health_and_migrations(client):
    assert client.get("/health").json()["database"] == "connected"
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Service.id))) == 4


def test_protected_endpoints(client):
    for path in ("/api/overview", "/api/services", "/api/models", "/api/incidents", "/api/settings", "/api/audit"):
        assert client.get(path).status_code == 401
    assert client.get("/api/services", headers={"Authorization": "Bearer forged"}).status_code == 401


def test_auth_hash_login_and_revocation(client):
    password = secrets.token_urlsafe(20)
    payload = {"email": "auth@test.local", "password": password, "name": "Auth tester"}
    r = client.post("/api/auth/register", json=payload)
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "viewer"
    assert client.post("/api/auth/register", json=payload).status_code == 409
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == payload["email"]))
        assert user.password_hash.startswith("$argon2") and password not in user.password_hash
    wrong = client.post("/api/auth/login", json={"email": payload["email"], "password": "incorrect-password"})
    assert wrong.status_code == 401
    login = client.post("/api/auth/login", json=payload)
    assert login.status_code == 200
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_validation_and_roles(client, admin_headers, viewer_headers):
    assert client.post("/api/auth/register", json={"name": "a", "email": "bad", "password": "short"}).status_code == 422
    assert client.post("/api/services/payments/fault", headers=viewer_headers, json={"fault": "crash"}).status_code == 403
    assert client.post("/api/services/payments/fault", headers=admin_headers, json={"fault": "delete_database"}).status_code == 422
    assert client.get("/api/telemetry?limit=999999", headers=admin_headers).status_code == 422
    assert client.get("/api/telemetry?service_id=missing", headers=admin_headers).status_code == 404
    viewer = client.get("/api/auth/me", headers=viewer_headers).json()
    assert client.patch(f"/api/users/{viewer['id']}/role", headers=viewer_headers, json={"role": "admin"}).status_code == 403


def test_telemetry_and_prediction_pipeline(client, admin_headers):
    overview = client.get("/api/overview", headers=admin_headers).json()
    assert len(overview["services"]) == 4 and overview["source"] == "simulation"
    for service in overview["services"]:
        point = service["latest"]
        assert 0 <= point["failure_probability"] <= 1
        assert isinstance(point["anomaly_score"], float)
        assert point["explanation"]["shap"]
        assert point["explanation"]["forecast"]["cpu"]["horizon_seconds"] == 60
    predictions = client.get("/api/predictions", headers=admin_headers).json()
    assert len(predictions) == 4
    assert client.get("/api/models", headers=admin_headers).json()["status"] == "ready"


def test_fault_generation_and_retention(client, admin_headers):
    assert client.post("/api/services/inventory/fault", headers=admin_headers, json={"fault": "crash"}).status_code == 200
    with SessionLocal() as db:
        service = db.get(Service, "inventory")
        service.fault_ticks = 20
        db.commit()
        old = db.scalar(select(Telemetry).where(Telemetry.service_id == "inventory").limit(1))
        old.timestamp = utcnow() - timedelta(hours=30)
        db.commit()
        simulation_tick(db, app.state.models, 24, timestamp=latest(db, "inventory").timestamp.replace(tzinfo=timezone.utc) + timedelta(seconds=5))
        assert db.scalar(select(func.count(Telemetry.id)).where(Telemetry.timestamp < utcnow()-timedelta(hours=24))) == 0
    points = client.get("/api/telemetry?service_id=inventory&limit=1", headers=admin_headers).json()["items"]
    assert points[0]["available"] is False and points[0]["is_anomaly"] is True
    incidents = client.get("/api/incidents?service_id=inventory&status=open", headers=admin_headers).json()
    assert incidents["total"] >= 1


def test_incident_lifecycle(client, admin_headers, viewer_headers):
    payload = {"title": "Investigate test payment latency", "service_id": "payments", "severity": "high"}
    assert client.post("/api/incidents", headers=viewer_headers, json=payload).status_code == 403
    r = client.post("/api/incidents", headers=admin_headers, json=payload)
    assert r.status_code == 201
    iid = r.json()["id"]
    assert client.patch(f"/api/incidents/{iid}", headers=admin_headers, json={"status": "resolved"}).status_code == 422
    assert client.patch(f"/api/incidents/{iid}", headers=admin_headers, json={"status": "investigating"}).status_code == 200
    assert client.patch(f"/api/incidents/{iid}", headers=admin_headers, json={"status": "resolved", "resolution_notes": "Verified recovery from captured test samples."}).status_code == 200
    detail = client.get(f"/api/incidents/{iid}", headers=admin_headers).json()
    assert detail["resolved_at"] and len(detail["timeline"]) == 3 and detail["analysis"]["evidence"]
    filtered = client.get("/api/incidents?status=resolved&severity=high&service_id=payments&page_size=1", headers=admin_headers).json()
    assert filtered["total"] >= 1 and len(filtered["items"]) == 1


def test_local_rag_and_rca(client, admin_headers):
    r = client.post("/api/assistant", headers=admin_headers, json={"question": "Why is payment service latency high?"})
    assert r.status_code == 200
    result = r.json()
    assert result["engine"] == "deterministic_rag" and result["sources"]
    assert "no external LLM" in result["answer"]
    assert any(s["id"] == "service:payments" for s in result["sources"])
    analysis = client.get("/api/rca/payments", headers=admin_headers).json()
    assert "Correlation" in analysis["uncertainty"]
    assert "orders" in analysis["affected_services"]


def test_remediation_approval_audit_and_idempotency(client, admin_headers, viewer_headers):
    r = client.post("/api/remediations", headers=admin_headers, json={"service_id": "inventory", "action": "restart"})
    assert r.status_code == 201
    action = r.json()
    assert action["status"] == "pending_approval"
    with SessionLocal() as db:
        assert db.get(Service, "inventory").fault == "crash"
    path = f"/api/remediations/{action['id']}/approve"
    assert client.post(path, headers=viewer_headers, json={"confirmation": f"APPROVE {action['id']}"}).status_code == 403
    assert client.post(path, headers=admin_headers, json={"confirmation": "yes"}).status_code == 422
    approved = client.post(path, headers=admin_headers, json={"confirmation": f"APPROVE {action['id']}"})
    assert approved.status_code == 200 and approved.json()["status"] == "succeeded"
    assert client.post(path, headers=admin_headers, json={"confirmation": f"APPROVE {action['id']}"}).status_code == 409
    with SessionLocal() as db:
        assert db.get(Service, "inventory").fault is None
        assert db.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "remediation.succeeded")) >= 1


def test_remediation_failure_and_cancel(client, admin_headers):
    with SessionLocal() as db:
        db.get(Service, "authentication").replicas = 6
        db.commit()
    action = client.post("/api/remediations", headers=admin_headers, json={"service_id": "authentication", "action": "scale"}).json()
    r = client.post(f"/api/remediations/{action['id']}/approve", headers=admin_headers, json={"confirmation": f"APPROVE {action['id']}"})
    assert r.json()["status"] == "failed"
    action = client.post("/api/remediations", headers=admin_headers, json={"service_id": "payments", "action": "clear_cache"}).json()
    assert client.post(f"/api/remediations/{action['id']}/cancel", headers=admin_headers).status_code == 200


def test_exports_analytics_and_metrics_auth(client, admin_headers):
    response = client.get("/api/export/telemetry.csv", headers=admin_headers)
    assert response.status_code == 200 and "failure_probability" in response.text.splitlines()[0]
    assert len(response.text.splitlines()) > 400
    assert len(client.get("/api/analytics", headers=admin_headers).json()["services"]) == 4
    assert client.get("/metrics").status_code == 401
    assert "pulseops_models_loaded" in client.get("/metrics", headers={"Authorization": "Bearer " + os.environ["METRICS_TOKEN"]}).text


def test_websocket_requires_session_and_rejects_origin(client, admin_headers):
    from starlette.websockets import WebSocketDisconnect
    import pytest
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"token": admin_headers["Authorization"].split()[1]})
        assert ws.receive_json()["type"] == "telemetry_updated"
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"origin": "https://untrusted.example"}):
            pass


def test_ingestion_validation(client, admin_headers):
    from app.ml.data import sample
    payload = {"service_id": "authentication", "timestamp": (utcnow()+timedelta(seconds=10)).isoformat(), **sample(0, 999)}
    assert client.post("/api/telemetry", headers=admin_headers, json=payload).status_code == 201
    assert client.post("/api/telemetry", headers=admin_headers, json=payload).status_code == 409
    payload["cpu"] = 101
    assert client.post("/api/telemetry", headers=admin_headers, json=payload).status_code == 422
