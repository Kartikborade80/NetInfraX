import re
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.rbac import ensure_default_roles, get_current_user
from app.core.security import (
    create_token,
    decode_token,
    decrypt_secret,
    encrypt_secret,
    generate_mfa_secret,
    get_mfa_provisioning_uri,
    hash_password,
    verify_password,
    verify_totp_code,
)
from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User, UserSession
from app.schemas.auth import (
    LoginRequest,
    MFADisableRequest,
    MFAEnableRequest,
    MFASetupResponse,
    MFAVerifyRequest,
    OrganizationOut,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterOrganizationRequest,
    SessionOut,
    TokenResponse,
    UserOut,
)
from app.services.audit import extract_client_ip, record_audit_log
from app.services.lab_seed import seed_isolated_lab_workspace

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _slugify(value: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "org"
    return f"{base[:72]}-{uuid.uuid4().hex[:6]}"


def _serialize_user(db: Session, user: User) -> UserOut:
    org = None
    if user.organization_id:
        org = db.get(Organization, user.organization_id)
    return UserOut(
        id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        full_name=user.full_name,
        job_title=user.job_title,
        phone=user.phone,
        is_active=user.is_active,
        mfa_enabled=user.mfa_enabled,
        theme_preference=user.theme_preference,
        last_login_at=user.last_login_at,
        role=user.role,
        organization=OrganizationOut.model_validate(org) if org else None,
    )


def _issue_session_tokens(
    db: Session,
    user: User,
    request: Request | None,
) -> TokenResponse:
    settings = get_settings()
    jti = uuid.uuid4().hex
    now = datetime.now(UTC)
    refresh_expires = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    session_row = UserSession(
        user_id=user.id,
        organization_id=user.organization_id,
        refresh_token_jti=jti,
        ip_address=extract_client_ip(request),
        user_agent=(request.headers.get("user-agent")[:500] if request and request.headers.get("user-agent") else None),
        expires_at=refresh_expires,
    )
    db.add(session_row)

    user.last_login_at = now
    user.last_login_ip = extract_client_ip(request)

    access_token = create_token(
        subject=str(user.id),
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        extra_claims={
            "org_id": str(user.organization_id) if user.organization_id else None,
            "role": user.role.name,
        },
    )
    refresh_token = create_token(
        subject=str(user.id),
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        extra_claims={"jti": jti},
    )
    return TokenResponse(
        mfa_required=False,
        access_token=access_token,
        refresh_token=refresh_token,
        user=_serialize_user(db, user),
    )


@router.post("/register-organization", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_organization(
    payload: RegisterOrganizationRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(User).where(User.email == payload.admin_email.lower()))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    roles = ensure_default_roles(db)
    is_lab = payload.environment_mode == "lab"

    org = Organization(
        name=payload.organization_name.strip(),
        slug=_slugify(payload.organization_name),
        industry=payload.industry,
        domain=payload.domain,
        contact_email=payload.admin_email.lower(),
        environment_mode=payload.environment_mode,
        is_demo=is_lab and payload.seed_lab_topology,
        is_active=True,
    )
    db.add(org)
    db.flush()

    user = User(
        organization_id=org.id,
        role_id=roles["org_admin"].id,
        email=payload.admin_email.lower(),
        full_name=payload.admin_full_name.strip(),
        password_hash=hash_password(payload.password),
        job_title="Organization Administrator",
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.refresh(user, ["role"])

    if is_lab and payload.seed_lab_topology:
        seed_isolated_lab_workspace(db, org, user)

    record_audit_log(
        db,
        actor=user,
        organization_id=org.id,
        action="organization.registered",
        resource_type="organization",
        resource_id=org.id,
        summary=f"Organization '{org.name}' registered in {org.environment_mode} mode",
        ip_address=extract_client_ip(request),
    )
    tokens = _issue_session_tokens(db, user, request)
    db.commit()
    return tokens


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user = db.scalar(
        select(User).options(joinedload(User.role)).where(User.email == payload.email.lower())
    )
    if not user or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            actor_email=payload.email.lower(),
            organization_id=user.organization_id if user else None,
            action="auth.login_failed",
            resource_type="user",
            resource_id=user.id if user else None,
            summary=f"Failed login attempt for {payload.email.lower()}",
            ip_address=extract_client_ip(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    if user.mfa_enabled:
        mfa_token = create_token(
            subject=str(user.id),
            token_type="mfa_challenge",
            expires_delta=timedelta(minutes=5),
        )
        return TokenResponse(mfa_required=True, mfa_token=mfa_token)

    record_audit_log(
        db,
        actor=user,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        summary=f"User {user.email} signed in",
        ip_address=extract_client_ip(request),
    )
    tokens = _issue_session_tokens(db, user, request)
    db.commit()
    return tokens


@router.post("/mfa/verify", response_model=TokenResponse)
def verify_mfa_login(
    payload: MFAVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    try:
        claims = decode_token(payload.mfa_token, expected_type="mfa_challenge")
        user_id = uuid.UUID(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA challenge token") from exc

    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if not user or not user.mfa_enabled or not user.mfa_secret_encrypted:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="MFA is not configured")

    secret = decrypt_secret(user.mfa_secret_encrypted)
    if not verify_totp_code(secret, payload.code):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authenticator code")

    record_audit_log(
        db,
        actor=user,
        action="auth.login_mfa",
        resource_type="user",
        resource_id=user.id,
        summary=f"User {user.email} completed MFA sign in",
        ip_address=extract_client_ip(request),
    )
    tokens = _issue_session_tokens(db, user, request)
    db.commit()
    return tokens


@router.post("/mfa/setup", response_model=MFASetupResponse)
def setup_mfa(current_user: User = Depends(get_current_user)):
    secret = generate_mfa_secret()
    uri = get_mfa_provisioning_uri(secret, current_user.email)
    return MFASetupResponse(secret=secret, provisioning_uri=uri)


@router.post("/mfa/enable", response_model=UserOut)
def enable_mfa(
    payload: MFAEnableRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_totp_code(payload.secret, payload.code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification code")

    current_user.mfa_secret_encrypted = encrypt_secret(payload.secret)
    current_user.mfa_enabled = True
    record_audit_log(
        db,
        actor=current_user,
        action="auth.mfa_enabled",
        resource_type="user",
        resource_id=current_user.id,
        summary=f"MFA enabled for {current_user.email}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(current_user, ["role"])
    return _serialize_user(db, current_user)


@router.post("/mfa/disable", response_model=UserOut)
def disable_mfa(
    payload: MFADisableRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid password")

    current_user.mfa_enabled = False
    current_user.mfa_secret_encrypted = None
    record_audit_log(
        db,
        actor=current_user,
        action="auth.mfa_disabled",
        resource_type="user",
        resource_id=current_user.id,
        summary=f"MFA disabled for {current_user.email}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(current_user, ["role"])
    return _serialize_user(db, current_user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    try:
        claims = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = uuid.UUID(claims["sub"])
        jti = claims["jti"]
    except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc

    session_row = db.scalar(select(UserSession).where(UserSession.refresh_token_jti == jti))
    now = datetime.now(UTC)
    if not session_row or session_row.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has been revoked")

    expires_at = session_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session expired")

    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")

    session_row.revoked_at = now
    tokens = _issue_session_tokens(db, user, request)
    db.commit()
    return tokens


@router.post("/logout")
def logout(
    payload: RefreshRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        claims = decode_token(payload.refresh_token, expected_type="refresh")
        jti = claims.get("jti")
    except jwt.InvalidTokenError:
        jti = None

    if jti:
        session_row = db.scalar(
            select(UserSession).where(
                UserSession.refresh_token_jti == jti,
                UserSession.user_id == current_user.id,
            )
        )
        if session_row and not session_row.revoked_at:
            session_row.revoked_at = datetime.now(UTC)

    record_audit_log(
        db,
        actor=current_user,
        action="auth.logout",
        resource_type="user",
        resource_id=current_user.id,
        summary=f"User {current_user.email} signed out",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return {"status": "signed_out"}


@router.get("/me", response_model=UserOut)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _serialize_user(db, current_user)


@router.patch("/me", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user, ["role"])
    return _serialize_user(db, current_user)


@router.get("/sessions", response_model=list[SessionOut])
def list_my_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(UserSession)
        .where(UserSession.user_id == current_user.id)
        .order_by(UserSession.created_at.desc())
        .limit(20)
    ).all()
    return list(rows)


@router.delete("/sessions/{session_id}")
def revoke_my_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(UserSession).where(UserSession.id == session_id, UserSession.user_id == current_user.id)
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    row.revoked_at = datetime.now(UTC)
    db.commit()
    return {"status": "revoked"}
