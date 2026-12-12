import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import ensure_default_roles, require_permission, resolve_organization_id
from app.core.security import hash_password
from app.db.session import get_db
from app.models.user import AuditLog, Role, User
from app.schemas.auth import RoleOut
from app.schemas.users import AuditLogOut, UserAdminOut, UserCreate, UserUpdate
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(tags=["Users, Roles & Audit Logs"])


@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    _: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    ensure_default_roles(db)
    db.commit()
    return list(db.scalars(select(Role).order_by(Role.name)).all())


@router.get("/users", response_model=list[UserAdminOut])
def list_users(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(User)
            .options(joinedload(User.role))
            .where(User.organization_id == org_id)
            .order_by(User.full_name)
        ).all()
    )


@router.post("/users", response_model=UserAdminOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    roles = ensure_default_roles(db)
    if payload.role_name not in roles:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown role name")
    if payload.role_name == "super_admin" and current_user.role.name != "super_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot assign super_admin role")

    user = User(
        organization_id=org_id,
        role_id=roles[payload.role_name].id,
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        job_title=payload.job_title,
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.refresh(user, ["role"])

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="user.created",
        resource_type="user",
        resource_id=user.id,
        summary=f"Created user {user.email} with role {payload.role_name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return user


@router.patch("/users/{user_id}", response_model=UserAdminOut)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
):
    target = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(User.id == user_id, User.organization_id == org_id)
    )
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    data = payload.model_dump(exclude_unset=True)
    if "role_name" in data and data["role_name"] is not None:
        role_name = data.pop("role_name")
        roles = ensure_default_roles(db)
        if role_name not in roles:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown role name")
        if role_name == "super_admin" and current_user.role.name != "super_admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot assign super_admin role")
        target.role_id = roles[role_name].id

    for field, value in data.items():
        setattr(target, field, value)

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="user.updated",
        resource_type="user",
        resource_id=target.id,
        summary=f"Updated user {target.email}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(target, ["role"])
    return target


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete your own account")
    target = db.scalar(select(User).where(User.id == user_id, User.organization_id == org_id))
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="user.deleted",
        resource_type="user",
        resource_id=target.id,
        summary=f"Removed user {target.email}",
        ip_address=extract_client_ip(request),
    )
    db.delete(target)
    db.commit()


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    action: str | None = None,
    resource_type: str | None = None,
    limit: int = 100,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).where(AuditLog.organization_id == org_id)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    stmt = stmt.order_by(AuditLog.created_at.desc()).limit(min(limit, 500))
    return list(db.scalars(stmt).all())
