"""Provision a random-password QA account against an isolated, QA-configured backend."""
from pathlib import Path
import json
import secrets
import urllib.request

root = Path(__file__).resolve().parent.parent
credential_path = root / ".env.e2e"
if credential_path.exists():
    print("Existing local E2E credentials preserved.")
    raise SystemExit(0)
email, password = "qa@pulseops.local", secrets.token_urlsafe(32)
request = urllib.request.Request("http://127.0.0.1:8000/api/auth/register", data=json.dumps({"email": email, "password": password, "name": "QA operator"}).encode(), headers={"Content-Type": "application/json"})
with urllib.request.urlopen(request, timeout=20) as response:
    account = json.load(response)
if account["user"]["role"] != "admin":
    raise SystemExit("Start the isolated QA backend with BOOTSTRAP_ADMIN_EMAIL=qa@pulseops.local before provisioning.")
credential_path.write_text(f"E2E_EMAIL={email}\nE2E_PASSWORD={password}\n", encoding="utf-8")
print("QA administrator provisioned. Random credentials saved only in ignored .env.e2e.")
