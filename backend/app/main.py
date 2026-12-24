"""FastAPI application entrypoint for OpsSentinel AI."""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.api.v1 import (
    audit,
    auth,
    deployments,
    devsecops,
    enterprise,
    health,
    monitoring,
    observability,
    organizations,
    reliability,
    remediation,
    services,
)
from app.core.config import get_settings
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
    async def prometheus_middleware(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        path = request.url.path
        HTTP_REQUESTS_TOTAL.labels(method=request.method, path=path, status=str(response.status_code)).inc()
        HTTP_REQUEST_LATENCY_SECONDS.labels(method=request.method, path=path).observe(elapsed)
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
    app.include_router(audit.router, prefix=prefix)

    return app


app = create_app()
