"""Authentication and session management endpoints."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User, UserSession
from app.schemas.auth import (
    ChangePasswordRequest,
    TokenPairResponse,
    TokenRefreshRequest,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _issue_session_tokens(db: Session, user: User, request: Request) -> TokenPairResponse:
    settings = get_settings()
    session_id = str(uuid.uuid4())
    refresh_token = create_refresh_token(subject=user.id, session_id=session_id)
    access_token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email, "is_super_admin": user.is_super_admin},
    )
    session = UserSession(
        id=session_id,
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
        expires_at=datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session)
    db.commit()
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.post("/register", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, request: Request, db: Session = Depends(get_db)):
    """Register a new user account and issue initial tokens."""
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        is_active=True,
        is_super_admin=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        action="user.registered",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
        details=f"Registered user {user.email}",
    )
    return _issue_session_tokens(db, user, request)


@router.post("/login", response_model=TokenPairResponse)
def login(payload: UserLoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate user with email and password."""
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )

    record_audit_log(
        db,
        action="user.logged_in",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
    )
    return _issue_session_tokens(db, user, request)


@router.post("/demo-session", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
def create_demo_session(request: Request, db: Session = Depends(get_db)):
    """Provision an isolated ephemeral user, organization, and demo services in public demo mode."""
    settings = get_settings()
    if not settings.is_public_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public demo mode is disabled on this server.",
        )

    from app.models.organization import Organization, OrganizationMember, Role
    from app.models.service import Service

    hex_id = uuid.uuid4().hex[:10]
    role = db.query(Role).filter(Role.name == "org_admin").first()
    if role is None:
        role = Role(name="org_admin", description="Organization administrator")
        db.add(role)
        db.flush()

    user = User(
        email=f"demo_{hex_id}@demo.opssentinel.example.com",
        full_name=f"Demo Visitor ({hex_id[:6]})",
        hashed_password=hash_password(uuid.uuid4().hex),
        is_active=True,
        is_super_admin=False,
    )
    db.add(user)
    db.flush()

    org = Organization(
        name=f"Public Demo Workspace ({hex_id[:6]})",
        slug=f"public-demo-{hex_id}",
        description="Isolated ephemeral public demonstration workspace.",
    )
    db.add(org)
    db.flush()

    db.add(
        OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role_name="org_admin",
            is_active=True,
        )
    )

    demo_services = [
        ("api-gateway", "gateway", "platform", "Public demo API gateway"),
        ("order-service", "backend", "commerce", "Public demo order processing service"),
        ("mock-payment-service", "backend", "payments", "Public demo simulated payment service"),
        ("postgres-primary", "database", "data", "Public demo primary database"),
    ]
    for svc_name, svc_type, owner_team, desc in demo_services:
        db.add(
            Service(
                organization_id=org.id,
                name=svc_name,
                service_type=svc_type,
                environment="demo",
                owner_team=owner_team,
                status="healthy",
                description=desc,
            )
        )

    session_id = str(uuid.uuid4())
    refresh_token = create_refresh_token(subject=user.id, session_id=session_id)
    access_token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email, "is_super_admin": False, "public_demo": True},
        expires_delta=timedelta(minutes=15),
    )
    session = UserSession(
        id=session_id,
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
        expires_at=datetime.now(UTC) + timedelta(hours=settings.DEMO_RETENTION_HOURS),
    )
    db.add(session)
    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        action="demo.session_created",
        resource_type="organization",
        actor_user_id=user.id,
        organization_id=org.id,
        resource_id=org.id,
        details=f"Provisioned isolated public demo workspace {org.slug}",
    )
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.post("/refresh", response_model=TokenPairResponse)
def refresh_tokens(payload: TokenRefreshRequest, request: Request, db: Session = Depends(get_db)):
    """Rotate a valid refresh token and revoke the previous session."""
    try:
        claims = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = claims.get("sub")
        session_id = claims.get("sid")
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.") from exc

    session = db.query(UserSession).filter(UserSession.id == session_id, UserSession.user_id == user_id).first()
    if not session or session.is_revoked or session.refresh_token_hash != hash_token(payload.refresh_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session is invalid or revoked.")

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at < datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session has expired.")

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive.")

    session.is_revoked = True
    db.commit()
    return _issue_session_tokens(db, user, request)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: TokenRefreshRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke the provided refresh session."""
    token_digest = hash_token(payload.refresh_token)
    session = (
        db.query(UserSession)
        .filter(UserSession.user_id == current_user.id, UserSession.refresh_token_hash == token_digest)
        .first()
    )
    if session:
        session.is_revoked = True
        db.commit()
    return None


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return current_user


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the authenticated user's profile."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change the authenticated user's password and revoke active sessions."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    current_user.hashed_password = hash_password(payload.new_password)
    db.query(UserSession).filter(UserSession.user_id == current_user.id).update({"is_revoked": True})
    db.commit()
    record_audit_log(
        db,
        action="user.password_changed",
        resource_type="user",
        actor_user_id=current_user.id,
        resource_id=current_user.id,
    )
    return None
