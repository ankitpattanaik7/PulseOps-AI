"""Run against a live local backend; creates an isolated viewer unless email is bootstrapped."""
import argparse
import json
import secrets
import urllib.request
import urllib.error

parser = argparse.ArgumentParser()
parser.add_argument("--base", default="http://localhost:8000")
parser.add_argument("--email", default="smoke-" + secrets.token_hex(4) + "@pulseops.local")
args = parser.parse_args()
token = ""


def request(path, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(args.base + path, data=json.dumps(body).encode() if body is not None else None, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


assert request("/health")["status"] == "ok"
account = request("/api/auth/register", {"email": args.email, "name": "Smoke verification", "password": secrets.token_urlsafe(24)})
token = account["access_token"]
overview = request("/api/overview")
assert len(overview["services"]) == 4
assert any(s["latest"]["failure_probability"] is not None for s in overview["services"])
assert request("/api/models")["status"] == "ready"
assistant = request("/api/assistant", {"question": "Which service has the highest failure risk?"})
assert assistant["sources"] and assistant["engine"] == "deterministic_rag"
assert len(request("/api/analytics")["services"]) == 4
request("/api/auth/logout", {})
print(json.dumps({"health": "passed", "registration": "passed", "authenticated_dashboard": "passed", "model_inference": "passed", "assistant_fallback": "passed", "analytics": "passed", "logout": "passed"}, indent=2))
