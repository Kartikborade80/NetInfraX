import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import require_permission, resolve_organization_id
from app.db.session import get_db
from app.models.device import Device
from app.models.infrastructure import NetworkRack, RackItem
from app.models.user import User
from app.schemas.infrastructure import (
    RackCreate,
    RackItemCreate,
    RackItemOut,
    RackItemUpdate,
    RackOut,
    RackUpdate,
)
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(prefix="/racks", tags=["Network Rack Management"])


def _sides_conflict(a: str, b: str) -> bool:
    if a == "full" or b == "full":
        return True
    return a == b


def _check_rack_collision(
    rack: NetworkRack,
    u_start: int,
    u_height: int,
    mounting_side: str,
    exclude_item_id: uuid.UUID | None = None,
) -> None:
    u_end = u_start + u_height - 1
    if u_start < 1 or u_end > rack.total_units:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Item range U{u_start}-U{u_end} exceeds rack height ({rack.total_units}U)",
        )
    for item in rack.items:
        if exclude_item_id and item.id == exclude_item_id:
            continue
        item_end = item.u_start + item.u_height - 1
        overlaps_u = not (u_end < item.u_start or u_start > item_end)
        if overlaps_u and _sides_conflict(mounting_side, item.mounting_side):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Rack slot collision at U{item.u_start}-U{item_end} ({item.mounting_side}) with '{item.label}'",
            )


def _serialize_rack(rack: NetworkRack) -> RackOut:
    occupied_units = set()
    power_total = 0
    for item in rack.items:
        for u in range(item.u_start, item.u_start + item.u_height):
            occupied_units.add(u)
        if item.power_draw_watts:
            power_total += item.power_draw_watts

    used = len(occupied_units)
    available = max(rack.total_units - used, 0)
    util = round((used / rack.total_units) * 100.0, 1) if rack.total_units > 0 else 0.0
    return RackOut(
        id=rack.id,
        organization_id=rack.organization_id,
        branch_id=rack.branch_id,
        building_id=rack.building_id,
        floor_id=rack.floor_id,
        department_id=rack.department_id,
        name=rack.name,
        code=rack.code,
        total_units=rack.total_units,
        location_detail=rack.location_detail,
        power_capacity_watts=rack.power_capacity_watts,
        notes=rack.notes,
        items=[RackItemOut.model_validate(i) for i in rack.items],
        used_units=used,
        available_units=available,
        utilization_percent=util,
        total_power_draw_watts=power_total,
        created_at=rack.created_at,
    )


def _get_rack(db: Session, rack_id: uuid.UUID, org_id: uuid.UUID) -> NetworkRack:
    rack = db.scalar(
        select(NetworkRack)
        .options(joinedload(NetworkRack.items))
        .where(NetworkRack.id == rack_id, NetworkRack.organization_id == org_id)
    )
    if not rack:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rack not found")
    return rack


@router.get("", response_model=list[RackOut])
def list_racks(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    racks = list(
        db.scalars(
            select(NetworkRack)
            .options(joinedload(NetworkRack.items))
            .where(NetworkRack.organization_id == org_id)
            .order_by(NetworkRack.name)
        )
        .unique()
        .all()
    )
    return [_serialize_rack(r) for r in racks]


@router.post("", response_model=RackOut, status_code=status.HTTP_201_CREATED)
def create_rack(
    payload: RackCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rack = NetworkRack(organization_id=org_id, **payload.model_dump())
    db.add(rack)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="rack.created",
        resource_type="rack",
        resource_id=rack.id,
        summary=f"Created rack {rack.name} ({rack.total_units}U)",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return _serialize_rack(_get_rack(db, rack.id, org_id))


@router.get("/{rack_id}", response_model=RackOut)
def get_rack(
    rack_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return _serialize_rack(_get_rack(db, rack_id, org_id))


@router.patch("/{rack_id}", response_model=RackOut)
def update_rack(
    rack_id: uuid.UUID,
    payload: RackUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rack = _get_rack(db, rack_id, org_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rack, field, value)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="rack.updated",
        resource_type="rack",
        resource_id=rack.id,
        summary=f"Updated rack {rack.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return _serialize_rack(_get_rack(db, rack.id, org_id))


@router.delete("/{rack_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rack(
    rack_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rack = _get_rack(db, rack_id, org_id)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="rack.deleted",
        resource_type="rack",
        resource_id=rack.id,
        summary=f"Deleted rack {rack.name}",
        ip_address=extract_client_ip(request),
    )
    db.delete(rack)
    db.commit()


@router.post("/{rack_id}/items", response_model=RackItemOut, status_code=status.HTTP_201_CREATED)
def add_rack_item(
    rack_id: uuid.UUID,
    payload: RackItemCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rack = _get_rack(db, rack_id, org_id)
    if payload.device_id:
        dev = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id))
        if not dev:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked device not found")
        dev.rack_name = rack.name
        dev.rack_unit = payload.u_start

    _check_rack_collision(rack, payload.u_start, payload.u_height, payload.mounting_side)
    item = RackItem(organization_id=org_id, rack_id=rack.id, **payload.model_dump())
    db.add(item)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="rack.item_mounted",
        resource_type="rack",
        resource_id=rack.id,
        summary=f"Mounted '{item.label}' at U{item.u_start} ({item.mounting_side}) in {rack.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(item)
    return item


@router.patch("/{rack_id}/items/{item_id}", response_model=RackItemOut)
def update_rack_item(
    rack_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: RackItemUpdate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rack = _get_rack(db, rack_id, org_id)
    item = next((i for i in rack.items if i.id == item_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rack item not found")

    data = payload.model_dump(exclude_unset=True)
    new_u = data.get("u_start", item.u_start)
    new_h = data.get("u_height", item.u_height)
    new_side = data.get("mounting_side", item.mounting_side)
    _check_rack_collision(rack, new_u, new_h, new_side, exclude_item_id=item.id)

    for field, value in data.items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{rack_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rack_item(
    rack_id: uuid.UUID,
    item_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rack = _get_rack(db, rack_id, org_id)
    item = next((i for i in rack.items if i.id == item_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rack item not found")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="rack.item_unmounted",
        resource_type="rack",
        resource_id=rack.id,
        summary=f"Removed '{item.label}' from rack {rack.name}",
        ip_address=extract_client_ip(request),
    )
    db.delete(item)
    db.commit()
