from contextlib import asynccontextmanager
from time import perf_counter
from datetime import datetime, timezone
import uuid
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.api import router
from app.administration import router as administration_router
from app.history import router as history_router
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.seed import seed_database


settings = get_settings()
redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
REQUESTS = Counter("globalcommerce_http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("globalcommerce_http_request_duration_seconds", "HTTP request latency", ["method", "path"])


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed_database(db)
    yield
    await redis_client.aclose()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Enterprise cross-border marketplace, inventory, logistics, forecasting, and commerce analytics API.",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_and_metrics(request: Request, call_next):
    started = perf_counter()
    request_id = str(uuid.uuid4())
    response = None
    if request.url.path not in {"/health", "/ready", "/metrics"}:
        try:
            minute = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
            client_ip = request.client.host if request.client else "unknown"
            key = f"rate:{client_ip}:{minute}"
            count = await redis_client.incr(key)
            if count == 1:
                await redis_client.expire(key, 70)
            if count > settings.rate_limit_per_minute:
                response = JSONResponse(status_code=429, content={"detail": "Rate limit exceeded; please wait a minute"}, headers={"Retry-After": "60"})
        except RedisError:
            # Redis is an optimization and control layer; core commerce remains available if it fails.
            pass
    if response is None:
        try:
            response = await call_next(request)
        except Exception:
            logging.getLogger("globalcommerce").exception("Unhandled request failure id=%s", request_id)
            response = JSONResponse(status_code=500, content={"detail": "Unexpected server error. Check the server log using the request ID."})
    route = request.scope.get("route")
    path = getattr(route, "path", "unmatched")
    REQUESTS.labels(request.method, path, response.status_code).inc()
    LATENCY.labels(request.method, path).observe(perf_counter() - started)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Request-ID"] = request_id
    return response


# Outermost CORS middleware also decorates rate-limit and error responses.
app.add_middleware(CORSMiddleware,
    allow_origins=list({settings.frontend_origin, "http://127.0.0.1:3000", "http://localhost:3000"}),
    allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"], expose_headers=["X-Request-ID"])


@app.get("/health", tags=["Operations"])
def health() -> dict[str, str]:
    return {"status": "healthy", "service": "globalcommerce-api"}


@app.get("/ready", tags=["Operations"])
def ready() -> dict[str, str]:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(router)
app.include_router(administration_router)
app.include_router(history_router)


@app.exception_handler(IntegrityError)
async def integrity_conflict(_: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "A conflicting record exists or a referenced record changed. Refresh and try again."})
