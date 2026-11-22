import os
from pathlib import Path
import secrets
import tempfile

TEST_ROOT = Path(tempfile.mkdtemp(prefix="pulseops-tests-"))
os.environ["DATABASE_URL"] = "sqlite:///" + str(TEST_ROOT / "test.db").replace("\\", "/")
os.environ["JWT_SECRET"] = secrets.token_hex(32)
os.environ["BOOTSTRAP_ADMIN_EMAIL"] = "admin@test.local"
os.environ["SIMULATOR_ENABLED"] = "false"
os.environ["MODEL_DIR"] = str(TEST_ROOT / "artifacts")
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_BASE_URL"] = ""
os.environ["LLM_MODEL"] = ""
os.environ["METRICS_TOKEN"] = secrets.token_hex(24)

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from app.db import SessionLocal
from app.main import app
from app.ml.train import train
from app.telemetry import seed_services


@pytest.fixture(scope="session")
def trained():
    return train(TEST_ROOT / "artifacts", steps=1800)


@pytest.fixture(scope="session")
def client(trained):
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(app) as c:
        # Seed explicitly despite disabled background simulation, keeping API tests deterministic.
        from app.models import Service
        from sqlalchemy import delete
        with SessionLocal() as db:
            db.execute(delete(Service))
            db.commit()
            seed_services(db, app.state.models)
        yield c


@pytest.fixture(scope="session")
def admin_headers(client):
    r = client.post("/api/auth/register", json={"email": "admin@test.local", "name": "Test administrator", "password": secrets.token_urlsafe(24)})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="session")
def viewer_headers(client):
    r = client.post("/api/auth/register", json={"email": "viewer@test.local", "name": "Test viewer", "password": secrets.token_urlsafe(24)})
    assert r.status_code == 201
    return {"Authorization": "Bearer " + r.json()["access_token"]}
