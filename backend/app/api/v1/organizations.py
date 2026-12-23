"""Organization, membership, and RBAC role endpoints."""


from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_current_user, require_org_permission
from app.core.rbac import ROLE_DESCRIPTIONS, ROLE_PERMISSIONS, Permission, RoleName
from app.db.session import get_db
from app.models.organization import Organization, OrganizationMember
from app.models.user import User
from app.schemas.organization import (
    OrganizationCreateRequest,
    OrganizationMemberAddRequest,
    OrganizationMemberResponse,
    OrganizationMemberUpdateRequest,
    OrganizationResponse,
    RoleResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/organizations", tags=["Organizations & RBAC"])


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(_: User = Depends(get_current_user)):
    """List the 10 enterprise RBAC roles and their permissions."""
    return [
        RoleResponse(
            name=role.value,
            description=ROLE_DESCRIPTIONS[role.value],
            permissions=sorted(p.value for p in ROLE_PERMISSIONS[role.value]),
        )
        for role in RoleName
    ]


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new organization and assign the creator as org_admin."""
    existing = db.query(Organization).filter(Organization.slug == payload.slug.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Organization slug already exists.")

    org = Organization(
        name=payload.name.strip(),
        slug=payload.slug.lower(),
        description=payload.description.strip(),
    )
    db.add(org)
    db.flush()

    membership = OrganizationMember(
        organization_id=org.id,
        user_id=current_user.id,
        role_name=RoleName.ORG_ADMIN.value,
        is_active=True,
    )
    db.add(membership)
    db.commit()
    db.refresh(org)

    record_audit_log(
        db,
        action="organization.created",
        resource_type="organization",
        organization_id=org.id,
        actor_user_id=current_user.id,
        resource_id=org.id,
        details=f"Created organization '{org.name}'",
    )

    resp = OrganizationResponse.model_validate(org)
    resp.my_role = RoleName.ORG_ADMIN.value
    return resp


@router.get("", response_model=list[OrganizationResponse])
def list_my_organizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List organizations the current user belongs to."""
    rows = (
        db.query(Organization, OrganizationMember.role_name)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .filter(
            OrganizationMember.user_id == current_user.id,
            OrganizationMember.is_active.is_(True),
            Organization.is_active.is_(True),
        )
        .all()
    )
    results: list[OrganizationResponse] = []
    for org, role_name in rows:
        item = OrganizationResponse.model_validate(org)
        item.my_role = role_name
        results.append(item)
    return results


@router.get("/{org_id}/members", response_model=list[OrganizationMemberResponse])
def list_members(
    ctx: OrgContext = Depends(require_org_permission(Permission.MEMBERS_READ)),
    db: Session = Depends(get_db),
):
    """List members of the organization."""
    rows = (
        db.query(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .filter(OrganizationMember.organization_id == ctx.organization.id)
        .all()
    )
    return [
        OrganizationMemberResponse(
            id=m.id,
            organization_id=m.organization_id,
            user_id=m.user_id,
            user_email=u.email,
            user_full_name=u.full_name,
            role_name=m.role_name,
            is_active=m.is_active,
            created_at=m.created_at,
        )
        for m, u in rows
    ]


@router.post("/{org_id}/members", response_model=OrganizationMemberResponse, status_code=status.HTTP_201_CREATED)
def add_member(
    payload: OrganizationMemberAddRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MEMBERS_MANAGE)),
    db: Session = Depends(get_db),
):
    """Add an existing user to the organization with a specific role."""
    target_user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User with this email was not found.")

    if payload.role_name == RoleName.SUPER_ADMIN and not ctx.user.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a super_admin can assign the super_admin role.",
        )

    existing = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == ctx.organization.id,
            OrganizationMember.user_id == target_user.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User is already a member.")

    member = OrganizationMember(
        organization_id=ctx.organization.id,
        user_id=target_user.id,
        role_name=payload.role_name.value,
        is_active=True,
    )
    db.add(member)
    db.commit()
    db.refresh(member)

    record_audit_log(
        db,
        action="organization.member_added",
        resource_type="organization_member",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=member.id,
        details=f"Added {target_user.email} as {member.role_name}",
    )

    return OrganizationMemberResponse(
        id=member.id,
        organization_id=member.organization_id,
        user_id=member.user_id,
        user_email=target_user.email,
        user_full_name=target_user.full_name,
        role_name=member.role_name,
        is_active=member.is_active,
        created_at=member.created_at,
    )


@router.patch("/{org_id}/members/{member_id}", response_model=OrganizationMemberResponse)
def update_member(
    member_id: str,
    payload: OrganizationMemberUpdateRequest,
    ctx: OrgContext = Depends(require_org_permission(Permission.MEMBERS_MANAGE)),
    db: Session = Depends(get_db),
):
    """Update a member's role or active status."""
    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization member not found.")

    if payload.role_name is not None:
        if payload.role_name == RoleName.SUPER_ADMIN and not ctx.user.is_super_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a super_admin can assign the super_admin role.",
            )
        member.role_name = payload.role_name.value
    if payload.is_active is not None:
        member.is_active = payload.is_active

    db.commit()
    db.refresh(member)

    user = db.query(User).filter(User.id == member.user_id).first()
    record_audit_log(
        db,
        action="organization.member_updated",
        resource_type="organization_member",
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        resource_id=member.id,
        details=f"Updated role={member.role_name}, active={member.is_active}",
    )

    return OrganizationMemberResponse(
        id=member.id,
        organization_id=member.organization_id,
        user_id=member.user_id,
        user_email=user.email if user else "",
        user_full_name=user.full_name if user else "",
        role_name=member.role_name,
        is_active=member.is_active,
        created_at=member.created_at,
    )
