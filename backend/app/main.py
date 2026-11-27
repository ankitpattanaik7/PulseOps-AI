import asyncio
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
import json
import logging
import time
import secrets
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest
from . import api, auth, incidents, remediation
from .config import get_settings
from .db import SessionLocal, engine
from .ml.inference import ModelEngine
from .telemetry import seed_services, simulation_tick

class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {"time": self.formatTime(record), "level": record.levelname, "logger": record.name, "message": record.getMessage()}
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logging.basicConfig(level=logging.INFO, handlers=[handler])
logger = logging.getLogger("pulseops")
ticks = Counter("pulseops_simulation_ticks_total", "Completed simulation ticks")
errors = Counter("pulseops_simulation_errors_total", "Failed simulation ticks")
ready = Gauge("pulseops_models_loaded", "Whether trained models are loaded")
cpu_gauge = Gauge("pulseops_service_cpu_percent", "Latest simulated CPU", ["service"])
latency_gauge = Gauge("pulseops_service_latency_ms", "Latest simulated latency", ["service"])
risk_gauge = Gauge("pulseops_service_failure_probability", "Latest synthetic failure probability", ["service"])


def tick(app):
    from .models import Service
    from .telemetry import latest
    from sqlalchemy import select
    with SessionLocal() as db:
        simulation_tick(db, app.state.models, get_settings().telemetry_retention_hours)
        for service in db.scalars(select(Service)).all():
            point = latest(db, service.id)
            if point:
                cpu_gauge.labels(service.id).set(point.cpu)
                latency_gauge.labels(service.id).set(point.latency)
                risk_gauge.labels(service.id).set(point.failure_probability if point.failure_probability is not None else float("nan"))
    ticks.inc()


async def simulator(app):
    while True:
        await asyncio.sleep(get_settings().simulator_interval_seconds)
        try:
            await run_in_threadpool(tick, app)
        except Exception:
            errors.inc()
            logger.exception('"Simulation tick failed"')


async def maintenance():
    from .maintenance import prune
    def cleanup():
        with SessionLocal() as db:
            prune(db, get_settings().telemetry_retention_hours)
    while True:
        await asyncio.sleep(60)
        try:
            await run_in_threadpool(cleanup)
        except Exception:
            logger.exception('"Retention maintenance failed"')


@asynccontextmanager
async def lifespan(app):
    settings = get_settings()
    app.state.models = ModelEngine(settings.model_dir)
    app.state.models.load()
    ready.set(bool(app.state.models.bundle))
    with SessionLocal() as db:
        # Migrations are an explicit deployment step; never silently create tables here.
        db.execute(text("SELECT 1 FROM users LIMIT 1"))
        if settings.simulator_enabled:
            seed_services(db, app.state.models)
        else:
            from .telemetry import SERVICE_INFO
            from .models import Service
            for sid, name, desc, dependencies in SERVICE_INFO:
                if not db.get(Service, sid):
                    db.add(Service(id=sid, name=name, description=desc, dependencies=dependencies))
            db.commit()
    task = asyncio.create_task(simulator(app)) if settings.simulator_enabled else asyncio.create_task(maintenance())
    yield
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="PulseOps AI", version="1.0.0", description="Local-first infrastructure intelligence. All demo telemetry and model evaluation are synthetic.", lifespan=lifespan)
settings = get_settings()
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_credentials=False, allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type"])
attempts = OrderedDict()


@app.middleware("http")
async def guard(request: Request, call_next):
    limited = request.url.path in ("/api/auth/login", "/api/auth/register", "/api/assistant")
    if limited:
        key = (request.client.host if request.client else "unknown", request.url.path)
        now = time.monotonic()
        bucket = attempts.setdefault(key, deque())
        while bucket and bucket[0] < now - 60:
            bucket.popleft()
        if len(bucket) >= 20:
            return Response(json.dumps({"detail": "Too many requests. Try again in one minute."}), 429, media_type="application/json", headers={"Retry-After": "60"})
        bucket.append(now)
        if len(attempts) > 4096:
            attempts.popitem(last=False)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def safe_error(request: Request, exc: Exception):
    logger.exception('"Unhandled request error"', exc_info=exc)
    return Response(json.dumps({"detail": "An internal error occurred. Check the backend logs."}), 500, media_type="application/json")


app.include_router(auth.router)
app.include_router(api.router)
app.include_router(incidents.router)
app.include_router(remediation.router)


@app.get("/health", tags=["Health"])
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "models": "ready" if app.state.models.bundle else "unavailable", "simulation": settings.simulator_enabled}


@app.get("/metrics", include_in_schema=False)
def metrics(request: Request):
    token = get_settings().metrics_token
    authorization = request.headers.get("authorization", "")
    if not token or not secrets.compare_digest(authorization, f"Bearer {token}"):
        raise HTTPException(401, "Metrics authentication required")
    ready.set(bool(request.app.state.models.bundle))
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.websocket("/ws")
async def websocket(socket: WebSocket):
    origin = socket.headers.get("origin")
    if origin:
        allowed = settings.cors_origins.split(",")
        parsed = urlsplit(origin)
        same_origin = parsed.scheme in {"http", "https"} and parsed.netloc.lower() == socket.headers.get("host", "").lower()
        if origin not in allowed and not same_origin:
            await socket.close(code=1008)
            return
    await socket.accept()
    try:
        # Token travels in the first frame, never in URLs/access logs.
        message = await asyncio.wait_for(socket.receive_json(), timeout=10)
        token = message.get("token", "")
        while True:
            with SessionLocal() as db:
                auth.authenticate(token, db)
            await socket.send_json({"type": "telemetry_updated", "source": "simulation" if settings.simulator_enabled else "ingested"})
            await asyncio.sleep(5)
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    except (HTTPException, ValueError, TypeError, AttributeError):
        await socket.close(code=1008)


# The production image includes the Vite build and serves it from this API
# process. Local Compose keeps using the dedicated Nginx frontend container.
WEB_ROOT = Path(__file__).resolve().parents[1] / "web"
if WEB_ROOT.is_dir():
    if (WEB_ROOT / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=WEB_ROOT / "assets"), name="frontend-assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not found")
        root = WEB_ROOT.resolve()
        target = (root / path).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            raise HTTPException(404, "Not found")
        return FileResponse(target if target.is_file() else root / "index.html")


if settings.otel_enabled:
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    provider = TracerProvider(resource=Resource.create({"service.name": "pulseops-backend"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health,metrics")
