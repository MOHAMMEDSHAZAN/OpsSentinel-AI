"""Audit logging helper service."""


from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    organization_id: str | None = None,
    actor_user_id: str | None = None,
    resource_id: str | None = None,
    details: str = "",
) -> AuditLog:
    """Persist an immutable audit log entry."""
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
