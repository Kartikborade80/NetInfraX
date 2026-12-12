import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac import require_permission, resolve_organization_id
from app.core.security import decrypt_secret
from app.db.session import get_db
from app.models.device import Device, DeviceConfig, DeviceConnection, DeviceInterface
from app.models.infrastructure import Subnet, Vlan, VlanChangeProposal
from app.models.organization import Department
from app.models.user import User
from app.schemas.device import DeviceInterfaceOut
from app.schemas.infrastructure import (
    VlanChangeProposalCreate,
    VlanChangeProposalOut,
    VlanCreate,
    VlanOut,
    VlanUpdate,
)
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(prefix="/vlans", tags=["VLAN Management"])


def _port_matches_vlan(iface: DeviceInterface, vlan_num: int) -> tuple[bool, str | None]:
    if iface.mode == "access" and iface.vlan_id == vlan_num:
        return True, "access"
    if iface.mode == "trunk" and (
        iface.vlan_id == vlan_num or vlan_num in (iface.allowed_vlans or [])
    ):
        return True, "trunk"
    return False, None


def _serialize_vlan(
    vlan: Vlan,
    interfaces: list[DeviceInterface],
    subnet_map: dict[uuid.UUID, Subnet],
    dept_map: dict[uuid.UUID, Department],
) -> VlanOut:
    dev_ids = set()
    access_count = 0
    trunk_count = 0
    for iface in interfaces:
        matched, role = _port_matches_vlan(iface, vlan.vlan_id)
        if matched:
            dev_ids.add(iface.device_id)
            if role == "access":
                access_count += 1
            elif role == "trunk":
                trunk_count += 1

    subnet = subnet_map.get(vlan.subnet_id) if vlan.subnet_id else None
    dept = dept_map.get(vlan.department_id) if vlan.department_id else None
    return VlanOut(
        id=vlan.id,
        organization_id=vlan.organization_id,
        branch_id=vlan.branch_id,
        department_id=vlan.department_id,
        subnet_id=vlan.subnet_id,
        vlan_id=vlan.vlan_id,
        name=vlan.name,
        status=vlan.status,
        gateway_ip=vlan.gateway_ip,
        description=vlan.description,
        subnet_cidr=subnet.cidr if subnet else None,
        department_name=dept.name if dept else None,
        device_count=len(dev_ids),
        access_port_count=access_count,
        trunk_port_count=trunk_count,
        created_at=vlan.created_at,
    )


@router.get("", response_model=list[VlanOut])
def list_vlans(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    vlans = list(db.scalars(select(Vlan).where(Vlan.organization_id == org_id).order_by(Vlan.vlan_id)).all())
    interfaces = list(db.scalars(select(DeviceInterface).where(DeviceInterface.organization_id == org_id)).all())
    subnets = {s.id: s for s in db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all()}
    depts = {d.id: d for d in db.scalars(select(Department).where(Department.organization_id == org_id)).all()}
    return [_serialize_vlan(v, interfaces, subnets, depts) for v in vlans]


@router.post("", response_model=VlanOut, status_code=status.HTTP_201_CREATED)
def create_vlan(
    payload: VlanCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(Vlan).where(
            Vlan.organization_id == org_id,
            Vlan.vlan_id == payload.vlan_id,
            Vlan.branch_id == payload.branch_id,
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"VLAN {payload.vlan_id} already exists in this scope",
        )
    vlan = Vlan(organization_id=org_id, **payload.model_dump())
    db.add(vlan)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="vlan.created",
        resource_type="vlan",
        resource_id=vlan.id,
        summary=f"Created VLAN {vlan.vlan_id} ({vlan.name})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(vlan)
    interfaces = list(db.scalars(select(DeviceInterface).where(DeviceInterface.organization_id == org_id)).all())
    subnets = {s.id: s for s in db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all()}
    depts = {d.id: d for d in db.scalars(select(Department).where(Department.organization_id == org_id)).all()}
    return _serialize_vlan(vlan, interfaces, subnets, depts)


@router.get("/compare/diff")
def compare_documented_vs_actual_vlans(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    documented_vlans = {
        v.vlan_id: v
        for v in db.scalars(select(Vlan).where(Vlan.organization_id == org_id)).all()
    }
    interfaces = list(db.scalars(select(DeviceInterface).where(DeviceInterface.organization_id == org_id)).all())
    configs = list(db.scalars(select(DeviceConfig).where(DeviceConfig.organization_id == org_id)).all())
    devices = {d.id: d for d in db.scalars(select(Device).where(Device.organization_id == org_id)).all()}

    observed_vlans: set[int] = set()
    observed_sources: dict[int, set[str]] = {}

    for iface in interfaces:
        dev_name = devices[iface.device_id].name if iface.device_id in devices else "Device"
        if iface.vlan_id:
            observed_vlans.add(iface.vlan_id)
            observed_sources.setdefault(iface.vlan_id, set()).add(f"{dev_name}:{iface.port_name}")
        for vid in iface.allowed_vlans or []:
            observed_vlans.add(int(vid))
            observed_sources.setdefault(int(vid), set()).add(f"{dev_name}:{iface.port_name}(trunk)")

    # Parse VLAN declarations from stored running/startup configs
    for cfg in configs:
        dev_name = devices[cfg.device_id].name if cfg.device_id in devices else "Device"
        try:
            text = decrypt_secret(cfg.encrypted_content)
        except ValueError:
            continue
        for match in re.findall(r"(?:^|\n)\s*vlan\s+(\d+)", text, flags=re.IGNORECASE):
            vid = int(match)
            if 1 <= vid <= 4094:
                observed_vlans.add(vid)
                observed_sources.setdefault(vid, set()).add(f"{dev_name} ({cfg.config_type} config)")
        for match in re.findall(r"switchport\s+access\s+vlan\s+(\d+)", text, flags=re.IGNORECASE):
            vid = int(match)
            if 1 <= vid <= 4094:
                observed_vlans.add(vid)
                observed_sources.setdefault(vid, set()).add(f"{dev_name} (access config)")

    all_ids = sorted(set(documented_vlans.keys()) | observed_vlans)
    diff_rows = []
    for vid in all_ids:
        doc = documented_vlans.get(vid)
        obs = sorted(observed_sources.get(vid, set()))
        if doc and obs:
            state = "matched"
        elif doc and not obs:
            state = "documented_only"
        else:
            state = "undocumented_observed"
        diff_rows.append({
            "vlan_id": vid,
            "documented_name": doc.name if doc else None,
            "state": state,
            "observed_on": obs,
        })
    return {"items": diff_rows}


@router.get("/{vlan_record_id}")
def get_vlan_detail(
    vlan_record_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    vlan = db.scalar(select(Vlan).where(Vlan.id == vlan_record_id, Vlan.organization_id == org_id))
    if not vlan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="VLAN not found")

    interfaces = list(db.scalars(select(DeviceInterface).where(DeviceInterface.organization_id == org_id)).all())
    devices = {d.id: d for d in db.scalars(select(Device).where(Device.organization_id == org_id)).all()}
    connections = list(db.scalars(select(DeviceConnection).where(DeviceConnection.organization_id == org_id)).all())

    access_ports = []
    trunk_ports = []
    participating_device_ids = set()

    for iface in interfaces:
        matched, role = _port_matches_vlan(iface, vlan.vlan_id)
        if not matched:
            continue
        participating_device_ids.add(iface.device_id)
        dev = devices.get(iface.device_id)
        port_payload = {
            **DeviceInterfaceOut.model_validate(iface).model_dump(),
            "device_name": dev.name if dev else "Unknown",
        }
        if role == "access":
            access_ports.append(port_payload)
        else:
            trunk_ports.append(port_payload)

    vlan_devices = [devices[did] for did in participating_device_ids if did in devices]
    diagram_nodes = [
        {
            "id": str(d.id),
            "type": "networkDevice",
            "position": {"x": 120 + (idx % 4) * 240, "y": 80 + (idx // 4) * 160},
            "data": {
                "deviceId": str(d.id),
                "label": d.name,
                "hostname": d.hostname,
                "deviceType": d.device_type,
                "ip": d.management_ip,
                "status": d.status,
            },
        }
        for idx, d in enumerate(vlan_devices)
    ]
    diagram_edges = [
        {
            "id": str(c.id),
            "source": str(c.source_device_id),
            "target": str(c.target_device_id),
            "type": "networkConnection",
            "data": {
                "connectionType": c.connection_type,
                "cableType": c.cable_type,
                "speedMbps": c.speed_mbps,
                "label": c.label or f"VLAN {vlan.vlan_id}",
            },
        }
        for c in connections
        if c.source_device_id in participating_device_ids and c.target_device_id in participating_device_ids
    ]

    proposals = list(
        db.scalars(
            select(VlanChangeProposal)
            .where(VlanChangeProposal.vlan_record_id == vlan.id, VlanChangeProposal.organization_id == org_id)
            .order_by(VlanChangeProposal.created_at.desc())
        ).all()
    )
    subnets = {s.id: s for s in db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all()}
    depts = {d.id: d for d in db.scalars(select(Department).where(Department.organization_id == org_id)).all()}

    return {
        "vlan": _serialize_vlan(vlan, interfaces, subnets, depts),
        "devices": [{"id": str(d.id), "name": d.name, "device_type": d.device_type, "management_ip": d.management_ip, "status": d.status} for d in vlan_devices],
        "access_ports": access_ports,
        "trunk_ports": trunk_ports,
        "diagram": {"nodes": diagram_nodes, "edges": diagram_edges},
        "proposals": [
            VlanChangeProposalOut(
                id=p.id,
                vlan_record_id=p.vlan_record_id,
                device_id=p.device_id,
                device_name=devices[p.device_id].name if p.device_id in devices else None,
                change_summary=p.change_summary,
                proposed_commands=p.proposed_commands,
                status=p.status,
                created_at=p.created_at,
            )
            for p in proposals
        ],
    }


@router.patch("/{vlan_record_id}", response_model=VlanOut)
def update_vlan(
    vlan_record_id: uuid.UUID,
    payload: VlanUpdate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    vlan = db.scalar(select(Vlan).where(Vlan.id == vlan_record_id, Vlan.organization_id == org_id))
    if not vlan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="VLAN not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(vlan, field, value)
    db.commit()
    db.refresh(vlan)
    interfaces = list(db.scalars(select(DeviceInterface).where(DeviceInterface.organization_id == org_id)).all())
    subnets = {s.id: s for s in db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all()}
    depts = {d.id: d for d in db.scalars(select(Department).where(Department.organization_id == org_id)).all()}
    return _serialize_vlan(vlan, interfaces, subnets, depts)


@router.delete("/{vlan_record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vlan(
    vlan_record_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    vlan = db.scalar(select(Vlan).where(Vlan.id == vlan_record_id, Vlan.organization_id == org_id))
    if not vlan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="VLAN not found")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="vlan.deleted",
        resource_type="vlan",
        resource_id=vlan.id,
        summary=f"Deleted VLAN {vlan.vlan_id} ({vlan.name})",
        ip_address=extract_client_ip(request),
    )
    db.delete(vlan)
    db.commit()


@router.post("/{vlan_record_id}/proposals", response_model=VlanChangeProposalOut, status_code=status.HTTP_201_CREATED)
def propose_vlan_change(
    vlan_record_id: uuid.UUID,
    payload: VlanChangeProposalCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:propose")),
    db: Session = Depends(get_db),
):
    vlan = db.scalar(select(Vlan).where(Vlan.id == vlan_record_id, Vlan.organization_id == org_id))
    if not vlan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="VLAN not found")
    dev = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id))
    if not dev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    prop = VlanChangeProposal(
        organization_id=org_id,
        vlan_record_id=vlan.id,
        device_id=dev.id,
        requested_by_id=current_user.id,
        change_summary=payload.change_summary,
        proposed_commands=payload.proposed_commands,
        status="pending",
    )
    db.add(prop)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="vlan.change_proposed",
        resource_type="vlan",
        resource_id=vlan.id,
        summary=f"Proposed VLAN {vlan.vlan_id} change on {dev.name}: {prop.change_summary}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(prop)
    return VlanChangeProposalOut(
        id=prop.id,
        vlan_record_id=prop.vlan_record_id,
        device_id=prop.device_id,
        device_name=dev.name,
        change_summary=prop.change_summary,
        proposed_commands=prop.proposed_commands,
        status=prop.status,
        created_at=prop.created_at,
    )


@router.patch("/proposals/{proposal_id}", response_model=VlanChangeProposalOut)
def decide_vlan_proposal(
    proposal_id: uuid.UUID,
    decision: str,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:approve")),
    db: Session = Depends(get_db),
):
    if decision not in ("approved", "rejected", "applied"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid proposal decision")
    prop = db.scalar(
        select(VlanChangeProposal).where(
            VlanChangeProposal.id == proposal_id, VlanChangeProposal.organization_id == org_id
        )
    )
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found")
    prop.status = decision
    prop.approved_by_id = current_user.id
    dev = db.get(Device, prop.device_id)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action=f"vlan.proposal_{decision}",
        resource_type="vlan",
        resource_id=prop.vlan_record_id,
        summary=f"Marked VLAN proposal {decision} on {dev.name if dev else prop.device_id}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(prop)
    return VlanChangeProposalOut(
        id=prop.id,
        vlan_record_id=prop.vlan_record_id,
        device_id=prop.device_id,
        device_name=dev.name if dev else None,
        change_summary=prop.change_summary,
        proposed_commands=prop.proposed_commands,
        status=prop.status,
        created_at=prop.created_at,
    )
