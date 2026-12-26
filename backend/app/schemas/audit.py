"""Audit log schema."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: str | None
    actor_user_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    details: str
    created_at: datetime
