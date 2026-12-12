import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import require_permission, resolve_organization_id
from app.db.session import get_db
from app.models.device import Device
from app.models.infrastructure import AssetHistoryRecord, NetworkAsset
from app.models.user import User
from app.schemas.device import DeviceOut
from app.schemas.infrastructure import (
    AssetCreate,
    AssetHistoryCreate,
    AssetHistoryOut,
    AssetOut,
    AssetUpdate,
)
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(prefix="/assets", tags=["Network Asset Management"])


def _serialize_asset(asset: NetworkAsset) -> AssetOut:
    return AssetOut(
        id=asset.id,
        organization_id=asset.organization_id,
        device_id=asset.device_id,
        branch_id=asset.branch_id,
        building_id=asset.building_id,
        floor_id=asset.floor_id,
        assigned_department_id=asset.assigned_department_id,
        asset_tag=asset.asset_tag,
        qr_token=asset.qr_token,
        qr_url_path=f"/assets/scan/{asset.qr_token}",
        device_name=asset.device_name,
        device_type=asset.device_type,
        manufacturer=asset.manufacturer,
        model_number=asset.model_number,
        serial_number=asset.serial_number,
        purchase_date=asset.purchase_date,
        purchase_cost=asset.purchase_cost,
        currency=asset.currency,
        supplier_name=asset.supplier_name,
        supplier_contact=asset.supplier_contact,
        warranty_expiry_date=asset.warranty_expiry_date,
        installation_location=asset.installation_location,
        lifecycle_status=asset.lifecycle_status,
        documents_json=asset.documents_json or [],
        notes=asset.notes,
        history_records=[AssetHistoryOut.model_validate(h) for h in asset.history_records],
        created_at=asset.created_at,
    )


def _get_asset(db: Session, asset_id: uuid.UUID, org_id: uuid.UUID) -> NetworkAsset:
    asset = db.scalar(
        select(NetworkAsset)
        .options(joinedload(NetworkAsset.history_records))
        .where(NetworkAsset.id == asset_id, NetworkAsset.organization_id == org_id)
    )
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


@router.get("", response_model=list[AssetOut])
def list_assets(
    search: str | None = None,
    lifecycle_status: str | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(NetworkAsset)
        .options(joinedload(NetworkAsset.history_records))
        .where(NetworkAsset.organization_id == org_id)
    )
    if search:
        p = f"%{search}%"
        stmt = stmt.where(
            or_(
                NetworkAsset.asset_tag.ilike(p),
                NetworkAsset.device_name.ilike(p),
                NetworkAsset.serial_number.ilike(p),
                NetworkAsset.manufacturer.ilike(p),
                NetworkAsset.qr_token.ilike(p),
            )
        )
    if lifecycle_status:
        stmt = stmt.where(NetworkAsset.lifecycle_status == lifecycle_status)
    rows = list(db.scalars(stmt.order_by(NetworkAsset.created_at.desc())).unique().all())
    return [_serialize_asset(a) for a in rows]


@router.post("", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    dup = db.scalar(
        select(NetworkAsset).where(
            NetworkAsset.organization_id == org_id,
            NetworkAsset.asset_tag == payload.asset_tag.strip(),
        )
    )
    if dup:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Asset tag already exists")

    if payload.device_id:
        dev = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id))
        if not dev:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked device not found")

    qr_token = f"NXA-{uuid.uuid4().hex[:12].upper()}"
    asset = NetworkAsset(
        organization_id=org_id,
        qr_token=qr_token,
        **payload.model_dump(),
    )
    db.add(asset)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="asset.created",
        resource_type="asset",
        resource_id=asset.id,
        summary=f"Registered asset {asset.asset_tag} ({asset.device_name})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return _serialize_asset(_get_asset(db, asset.id, org_id))


@router.get("/scan/{qr_token}")
def scan_asset_qr(
    qr_token: str,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    asset = db.scalar(
        select(NetworkAsset)
        .options(joinedload(NetworkAsset.history_records))
        .where(NetworkAsset.qr_token == qr_token.strip(), NetworkAsset.organization_id == org_id)
    )
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No asset matches this QR token")

    device = db.get(Device, asset.device_id) if asset.device_id else None
    return {
        "asset": _serialize_asset(asset),
        "device": DeviceOut.model_validate(device) if device else None,
    }


@router.get("/{asset_id}", response_model=AssetOut)
def get_asset(
    asset_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return _serialize_asset(_get_asset(db, asset_id, org_id))


@router.patch("/{asset_id}", response_model=AssetOut)
def update_asset(
    asset_id: uuid.UUID,
    payload: AssetUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    asset = _get_asset(db, asset_id, org_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(asset, field, value)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="asset.updated",
        resource_type="asset",
        resource_id=asset.id,
        summary=f"Updated asset {asset.asset_tag}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return _serialize_asset(_get_asset(db, asset.id, org_id))


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(
    asset_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    asset = _get_asset(db, asset_id, org_id)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="asset.deleted",
        resource_type="asset",
        resource_id=asset.id,
        summary=f"Deleted asset {asset.asset_tag}",
        ip_address=extract_client_ip(request),
    )
    db.delete(asset)
    db.commit()


@router.post("/{asset_id}/history", response_model=AssetHistoryOut, status_code=status.HTTP_201_CREATED)
def add_asset_history(
    asset_id: uuid.UUID,
    payload: AssetHistoryCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    asset = _get_asset(db, asset_id, org_id)
    rec = AssetHistoryRecord(
        organization_id=org_id,
        asset_id=asset.id,
        record_type=payload.record_type,
        event_date=payload.event_date or date.today(),
        summary=payload.summary,
        performed_by=payload.performed_by or current_user.full_name,
        cost=payload.cost,
        notes=payload.notes,
    )
    db.add(rec)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action=f"asset.{payload.record_type}_logged",
        resource_type="asset",
        resource_id=asset.id,
        summary=f"{payload.record_type.capitalize()} logged for {asset.asset_tag}: {payload.summary}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(rec)
    return rec
