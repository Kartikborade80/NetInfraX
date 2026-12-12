import difflib
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.rbac import require_permission, resolve_organization_id
from app.core.security import decrypt_secret
from app.db.session import get_db
from app.models.device import Device, DeviceConfig, DeviceInterface
from app.models.operations import NetworkCollector, TroubleshootingTask
from app.models.organization import Organization
from app.models.user import User
from app.schemas.operations import TroubleshootingCreate, TroubleshootingOut
from app.services.audit import extract_client_ip, record_audit_log
from app.services.topology_graph import analyze_device_impact, find_network_path

router = APIRouter(prefix="/troubleshooting", tags=["Network Troubleshooting Tools"])


@router.get("/tasks", response_model=list[TroubleshootingOut])
def list_troubleshooting_tasks(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(TroubleshootingTask)
            .where(TroubleshootingTask.organization_id == org_id)
            .order_by(TroubleshootingTask.created_at.desc())
            .limit(40)
        ).all()
    )


@router.post("/tasks", response_model=TroubleshootingOut, status_code=status.HTTP_201_CREATED)
def dispatch_troubleshooting_task(
    payload: TroubleshootingCreate,
    request: Request,
    execute_lab_now: bool = False,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, org_id)
    collector = None
    if payload.collector_id:
        collector = db.scalar(
            select(NetworkCollector).where(
                NetworkCollector.id == payload.collector_id,
                NetworkCollector.organization_id == org_id,
            )
        )
        if not collector:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collector not found")

    task = TroubleshootingTask(
        organization_id=org_id,
        collector_id=payload.collector_id,
        device_id=payload.device_id,
        requested_by_id=current_user.id,
        operation=payload.operation,
        target=payload.target.strip(),
        status="queued",
    )
    db.add(task)
    db.flush()

    if execute_lab_now:
        if not org or org.environment_mode != "lab":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Instant lab simulation is only allowed in Isolated Lab workspaces",
            )
        task.status = "completed"
        task.completed_at = datetime.now(UTC)
        task.output_text = (
            f"[ISOLATED LAB] Executed {task.operation} against {task.target}\n"
            f"4 packets transmitted, 4 received, 0% packet loss, avg rtt = 2.4 ms"
        )
        task.result_json = {"mode": "isolated_lab", "reachable": True, "avg_rtt_ms": 2.4}

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action=f"troubleshooting.{payload.operation}",
        resource_type="troubleshooting_task",
        resource_id=task.id,
        summary=f"Dispatched {payload.operation} on {task.target}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(task)
    return task


@router.get("/search")
def search_network_identifiers(
    q: str,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    pattern = f"%{q.strip()}%"
    devices = list(
        db.scalars(
            select(Device).where(
                Device.organization_id == org_id,
                or_(
                    Device.name.ilike(pattern),
                    Device.hostname.ilike(pattern),
                    Device.management_ip.ilike(pattern),
                    Device.mac_address.ilike(pattern),
                ),
            )
        ).all()
    )
    interfaces = list(
        db.scalars(
            select(DeviceInterface).where(
                DeviceInterface.organization_id == org_id,
                or_(
                    DeviceInterface.mac_address.ilike(pattern),
                    DeviceInterface.ip_address.ilike(pattern),
                    DeviceInterface.port_name.ilike(pattern),
                ),
            )
        ).all()
    )
    if q.strip().isdigit():
        vid = int(q.strip())
        vlan_ports = list(
            db.scalars(
                select(DeviceInterface).where(
                    DeviceInterface.organization_id == org_id,
                    DeviceInterface.vlan_id == vid,
                )
            ).all()
        )
        seen = {i.id for i in interfaces}
        interfaces.extend([vp for vp in vlan_ports if vp.id not in seen])

    return {
        "devices": [
            {
                "id": str(d.id),
                "name": d.name,
                "device_type": d.device_type,
                "management_ip": d.management_ip,
                "mac_address": d.mac_address,
                "status": d.status,
            }
            for d in devices
        ],
        "interfaces": [
            {
                "id": str(i.id),
                "device_id": str(i.device_id),
                "port_name": i.port_name,
                "ip_address": i.ip_address,
                "mac_address": i.mac_address,
                "vlan_id": i.vlan_id,
                "status": i.status,
            }
            for i in interfaces
        ],
    }


@router.get("/path")
def trace_network_path(
    source_device_id: uuid.UUID,
    target_device_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return find_network_path(db, org_id, source_device_id, target_device_id)


@router.get("/impact/{device_id}")
def analyze_failure_impact(
    device_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    result = analyze_device_impact(db, org_id, device_id)
    if not result.get("found"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    return result


@router.get("/config-diff")
def compare_device_configs(
    left_config_id: uuid.UUID,
    right_config_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("configs:read")),
    db: Session = Depends(get_db),
):
    left = db.scalar(
        select(DeviceConfig).where(DeviceConfig.id == left_config_id, DeviceConfig.organization_id == org_id)
    )
    right = db.scalar(
        select(DeviceConfig).where(DeviceConfig.id == right_config_id, DeviceConfig.organization_id == org_id)
    )
    if not left or not right:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config snapshot not found")

    left_lines = decrypt_secret(left.encrypted_content).splitlines()
    right_lines = decrypt_secret(right.encrypted_content).splitlines()
    diff_lines = list(
        difflib.unified_diff(
            left_lines,
            right_lines,
            fromfile=f"{left.config_type}:{left.version_tag}",
            tofile=f"{right.config_type}:{right.version_tag}",
            lineterm="",
        )
    )
    return {"diff": "\n".join(diff_lines) or "No configuration differences"}
