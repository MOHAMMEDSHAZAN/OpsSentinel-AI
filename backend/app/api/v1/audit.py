"""Audit log endpoints."""


from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, require_org_permission
from app.core.rbac import Permission
from app.db.session import get_db
from app.models.audit import AuditLog
from app.schemas.audit import AuditLogResponse

router = APIRouter(prefix="/organizations/{org_id}/audit-logs", tags=["Audit Logs"])


@router.get("", response_model=list[AuditLogResponse])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: OrgContext = Depends(require_org_permission(Permission.AUDIT_READ)),
    db: Session = Depends(get_db),
):
    """List organization audit logs (requires audit:read permission)."""
    return (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == ctx.organization.id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
