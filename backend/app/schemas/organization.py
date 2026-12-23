"""Organization, member, and role schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.rbac import RoleName


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=120, pattern=r"^[a-z0-9-]+$")
    description: str = Field(default="", max_length=500)


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    description: str
    is_active: bool
    created_at: datetime
    my_role: str | None = None


class OrganizationMemberAddRequest(BaseModel):
    email: EmailStr
    role_name: RoleName


class OrganizationMemberUpdateRequest(BaseModel):
    role_name: RoleName | None = None
    is_active: bool | None = None


class OrganizationMemberResponse(BaseModel):
    id: str
    organization_id: str
    user_id: str
    user_email: str
    user_full_name: str
    role_name: str
    is_active: bool
    created_at: datetime


class RoleResponse(BaseModel):
    name: str
    description: str
    permissions: list[str]
