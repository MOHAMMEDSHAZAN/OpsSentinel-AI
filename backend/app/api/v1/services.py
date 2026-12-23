"""Service registry endpoints (tenant-isolated)."""


from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.service import Service
from app.schemas.service import ServiceCreateRequest, ServiceResponse, ServiceUpdateRequest
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations/{org_id}/services", tags=["Services"])


@router.get("", response_model=list[ServiceResponse])
def list_services(
    search: str | None = Query(default=None),
    environment: str | None = Query(default=None),
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_READ)),
    db: Session = Depends(get_db),
):
    """List services belonging to the organization."""
    query = db.query(Service).filter(Service.organization_id == ctx.organization.id)
    if search:
        query = query.filter(Service.name.ilike(f"%{search.strip()}%"))
    if environment:
        query = query.filter(Service.environment == environment.strip())
    return query.order_by(Service.created_at.desc()).all()


@router.post("", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    """Register a new application service in the organization."""
    service = Service(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        service_type=payload.service_type.strip(),
        environment=payload.environment.strip(),
        owner_team=payload.owner_team.strip(),
        description=payload.description.strip(),
        status="unknown",
    )
    db.add(service)
    db.commit()
    db.refresh(service)

    record_audit_log(
        db,
        action="service.created",
        resource_type="service",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=service.id,
        details=f"Registered service '{service.name}' ({service.environment})",
    )
    return service


@router.patch("/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: str,
    payload: ServiceUpdateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    """Update a registered service."""
    service = (
        db.query(Service)
        .filter(Service.id == service_id, Service.organization_id == ctx.organization.id)
        .first()
    )
    if not service:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(service, field, value.strip() if isinstance(value, str) else value)

    db.commit()
    db.refresh(service)
    return service


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: str,
    ctx: OrgContext = Depends(require_org_permission(Permission.SERVICES_WRITE)),
    db: Session = Depends(get_db),
):
    """Delete a registered service."""
    service = (
        db.query(Service)
        .filter(Service.id == service_id, Service.organization_id == ctx.organization.id)
        .first()
    )
    if not service:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")
    db.delete(service)
    db.commit()
    record_audit_log(
        db,
        action="service.deleted",
        resource_type="service",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=service_id,
        details=f"Deleted service '{service.name}'",
    )
    return None
