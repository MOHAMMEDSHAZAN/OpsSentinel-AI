"""Authentication, tenant isolation, and RBAC dependencies."""

from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.rbac import Permission, RoleName, role_has_permission
from app.core.security import decode_token
from app.db.session import get_db
from app.models.organization import Organization, OrganizationMember
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class OrgContext:
    """Verified organization membership and role context for a request."""

    organization: Organization
    user: User
    role_name: str


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate JWT access token and return the active User."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject.")
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or does not exist.",
        )
    return user


def get_org_context(
    org_id: str = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrgContext:
    """Verify organization exists and current user is an active member (or super_admin)."""
    org = db.query(Organization).filter(Organization.id == org_id, Organization.is_active.is_(True)).first()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")

    membership = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == current_user.id,
            OrganizationMember.is_active.is_(True),
        )
        .first()
    )
    if membership:
        return OrgContext(organization=org, user=current_user, role_name=membership.role_name)

    if current_user.is_super_admin:
        return OrgContext(organization=org, user=current_user, role_name=RoleName.SUPER_ADMIN.value)

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have access to this organization.",
    )


def require_org_permission(permission: Permission) -> Callable[[OrgContext], OrgContext]:
    """Dependency factory enforcing RBAC permission within the tenant."""

    def _checker(ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
        if not role_has_permission(ctx.role_name, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role_name}' lacks required permission '{permission.value}'.",
            )
        return ctx

    return _checker
