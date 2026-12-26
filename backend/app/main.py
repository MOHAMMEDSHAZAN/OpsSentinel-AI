"""FastAPI application entrypoint for OpsSentinel AI."""

import json
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.v1 import (
    audit,
    auth,
    deployments,
    devsecops,
    enterprise,
    health,
    integrations,
    monitoring,
    observability,
    organizations,
    platform,
    reliability,
    remediation,
    services,
)
from app.core.config import get_settings
from app.core.demo_guard import demo_rate_limiter
from app.core.rbac import ROLE_DESCRIPTIONS, RoleName
from app.core.telemetry import (
    HTTP_REQUEST_LATENCY_SECONDS,
    HTTP_REQUESTS_TOTAL,
    init_opentelemetry,
    prometheus_metrics_payload,
)
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import Role


def seed_roles(db: Session) -> None:
    """Ensure the 10 enterprise RBAC roles exist in the database."""
    for role in RoleName:
        existing = db.query(Role).filter(Role.name == role.value).first()
        if not existing:
            db.add(Role(name=role.value, description=ROLE_DESCRIPTIONS[role.value]))
    db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database schema, OpenTelemetry tracer, and seed core roles on startup."""
    init_opentelemetry()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_roles(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.2.0",
        description=(
            "AI-Powered Enterprise IT Reliability, Incident Management, "
            "DevSecOps & Infrastructure Optimization Platform"
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def observability_and_security_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        path = request.url.path
        if settings.is_public_demo and path not in {"/api/v1/health", "/api/v1/ready", "/metrics"}:
            trusted_proxy = os.getenv("TRUST_PROXY_HEADERS", "false").lower() == "true"
            forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip() if trusted_proxy else ""
            client_ip = forwarded or (request.client.host if request.client else "unknown")
            if not demo_rate_limiter.allow(client_ip, settings.DEMO_RATE_LIMIT_PER_MINUTE):
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Public demo rate limit exceeded. Please wait before retrying."},
                    headers={"Retry-After": "60", "X-Request-ID": request_id},
                )
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start

        HTTP_REQUESTS_TOTAL.labels(method=request.method, path=path, status=str(response.status_code)).inc()
        HTTP_REQUEST_LATENCY_SECONDS.labels(method=request.method, path=path).observe(elapsed)

        response.headers["X-Request-ID"] = request_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")

        logger = logging.getLogger("opssentinel.http")
        if logger.isEnabledFor(logging.INFO):
            logger.info(
                json.dumps(
                    {
                        "event": "http_request",
                        "request_id": request_id,
                        "method": request.method,
                        "path": path,
                        "status_code": response.status_code,
                        "duration_ms": round(elapsed * 1000, 2),
                    }
                )
            )
        return response

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics():
        payload, content_type = prometheus_metrics_payload()
        return Response(content=payload, media_type=content_type)

    prefix = settings.API_V1_PREFIX
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(organizations.router, prefix=prefix)
    app.include_router(services.router, prefix=prefix)
    app.include_router(monitoring.router, prefix=prefix)
    app.include_router(observability.router, prefix=prefix)
    app.include_router(reliability.router, prefix=prefix)
    app.include_router(deployments.router, prefix=prefix)
    app.include_router(devsecops.router, prefix=prefix)
    app.include_router(remediation.router, prefix=prefix)
    app.include_router(enterprise.router, prefix=prefix)
    app.include_router(integrations.router, prefix=prefix)
    app.include_router(platform.router, prefix=prefix)
    app.include_router(audit.router, prefix=prefix)

    return app


app = create_app()
