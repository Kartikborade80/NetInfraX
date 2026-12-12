import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac import (
    require_permission,
    require_roles,
    resolve_organization_id,
)
from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User
from app.schemas.auth import OrganizationOut
from app.schemas.hierarchy import OrganizationUpdate
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.get("/current", response_model=OrganizationOut)
def get_current_organization(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return org


@router.patch("/current", response_model=OrganizationOut)
def update_current_organization(
    payload: OrganizationUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("org:write")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(org, field, value)

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org.id,
        action="organization.updated",
        resource_type="organization",
        resource_id=org.id,
        summary=f"Updated organization profile for {org.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(org)
    return org


@router.get("", response_model=list[OrganizationOut])
def list_all_organizations(
    _: User = Depends(require_roles(["super_admin"])),
    db: Session = Depends(get_db),
):
    return list(db.scalars(select(Organization).order_by(Organization.created_at.desc())).all())


@router.patch("/{organization_id}/active", response_model=OrganizationOut)
def toggle_organization_active(
    organization_id: uuid.UUID,
    is_active: bool,
    request: Request,
    current_user: User = Depends(require_roles(["super_admin"])),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, organization_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    org.is_active = is_active
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org.id,
        action="organization.status_changed",
        resource_type="organization",
        resource_id=org.id,
        summary=f"Set organization {org.name} active={is_active}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(org)
    return org
