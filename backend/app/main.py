import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy import text

import app.models  # noqa: F401
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import SessionLocal, engine

settings = get_settings()

HTTP_REQUEST_COUNT = Counter(
    "netinfrax_http_requests_total",
    "Total HTTP requests processed by NetInfraX backend",
    ["method", "path", "status"],
)
HTTP_REQUEST_LATENCY = Histogram(
    "netinfrax_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)

_rate_window: dict[str, list[float]] = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.APP_ENV == "test":
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="NetInfraX API",
    version="0.1.0",
    description="Enterprise Network Infrastructure Management, Monitoring and Visualization API",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_and_metrics_middleware(request: Request, call_next):
    start = time.perf_counter()

    route_path = request.url.path
    exempt_from_rate_limit = (
        settings.APP_ENV == "test"
        or request.method == "OPTIONS"
        or route_path in ("/metrics", f"{settings.API_V1_PREFIX}/health")
    )
    if not exempt_from_rate_limit:
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        hits = [ts for ts in _rate_window.get(client_ip, []) if now - ts < 60.0]
        if len(hits) >= settings.RATE_LIMIT_PER_MINUTE:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
        hits.append(now)
        _rate_window[client_ip] = hits

    response = await call_next(request)
    duration = time.perf_counter() - start

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    HTTP_REQUEST_COUNT.labels(request.method, route_path, str(response.status_code)).inc()
    HTTP_REQUEST_LATENCY.labels(request.method, route_path).observe(duration)
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(f"{settings.API_V1_PREFIX}/health", tags=["Health"])
def health_check():
    db_status = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        db_status = "degraded"
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "database": db_status,
        "environment": settings.APP_ENV,
    }


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
