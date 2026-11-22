from datetime import timedelta, timezone
from unittest.mock import Mock
import httpx
import pytest
from sqlalchemy import select
from app.config import get_settings
from app.db import SessionLocal
from app.models import Service, Telemetry, utcnow
from app.telemetry import latest, metric_values, persist
from app.main import app


def test_external_provider_failure_falls_back_with_provenance(client, admin_headers, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-a-real-credential")
    monkeypatch.setattr(settings, "llm_base_url", "https://provider.invalid/v1")
    monkeypatch.setattr(settings, "llm_model", "test-model")
    monkeypatch.setattr(httpx, "post", Mock(side_effect=httpx.ConnectError("offline")))
    response = client.post("/api/assistant", headers=admin_headers, json={"question": "Explain payment latency"})
    assert response.status_code == 200
    assert response.json()["engine"] == "deterministic_rag"
    assert "unavailable" in response.json()["fallback_reason"]


def test_invalid_artifact_checksum_is_rejected(trained, tmp_path):
    import json
    from app.ml.inference import ModelEngine
    (tmp_path / "models.joblib").write_bytes(b"not trusted model data")
    (tmp_path / "manifest.json").write_text(json.dumps({"artifact": "models.joblib", "sha256": "0" * 64}))
    with pytest.raises(ValueError, match="checksum"):
        ModelEngine(tmp_path).load()


def test_inference_withheld_after_cadence_gap(client):
    with SessionLocal() as db:
        service = db.get(Service, "orders")
        point = latest(db, service.id)
        new = persist(db, service, metric_values(point), app.state.models, timestamp=point.timestamp.replace(tzinfo=timezone.utc) + timedelta(minutes=2), create_incident=False)
        assert new.failure_probability is None
        assert "data_quality" in new.explanation
        db.rollback()


def test_retention_in_ingestion_mode(client):
    from app.maintenance import prune
    with SessionLocal() as db:
        point = latest(db, "orders")
        sample = Telemetry(service_id="orders", timestamp=utcnow()-timedelta(days=3), source="ingested", **metric_values(point))
        db.add(sample)
        db.commit()
        removed = prune(db, 24)
        assert removed["telemetry"] >= 1


def test_role_changes_and_profile(client, admin_headers, viewer_headers):
    user = client.get("/api/auth/me", headers=viewer_headers).json()
    assert client.patch("/api/auth/me", headers=viewer_headers, json={"name": "Updated viewer"}).json()["name"] == "Updated viewer"
    assert client.patch(f"/api/users/{user['id']}/role", headers=admin_headers, json={"role": "operator"}).status_code == 200
    assert client.get("/api/users", headers=viewer_headers).status_code == 200
    assert client.patch(f"/api/users/{user['id']}/role", headers=admin_headers, json={"role": "viewer"}).status_code == 200
