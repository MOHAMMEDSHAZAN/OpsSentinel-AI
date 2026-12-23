"""FastAPI application entrypoint for OpsSentinel AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.api.v1 import audit, auth, health, monitoring, organizations, services
from app.core.config import get_settings
from app.core.rbac import ROLE_DESCRIPTIONS, RoleName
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
    """Initialize database schema and seed core roles on startup."""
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
        version="0.1.0",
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

    prefix = settings.API_V1_PREFIX
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(organizations.router, prefix=prefix)
    app.include_router(services.router, prefix=prefix)
    app.include_router(monitoring.router, prefix=prefix)
    app.include_router(audit.router, prefix=prefix)

    return app


app = create_app()
