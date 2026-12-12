import hashlib
import re
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rbac import require_permission, resolve_organization_id, user_has_permission
from app.core.security import decrypt_secret, encrypt_secret
from app.db.session import get_db
from app.models.device import (
    CustomDeviceType,
    Device,
    DeviceConfig,
    DeviceConnection,
    DeviceDocument,
    DeviceInterface,
)
from app.models.organization import Organization
from app.models.user import AuditLog, User
from app.schemas.device import (
    CustomDeviceTypeCreate,
    CustomDeviceTypeOut,
    DeviceConfigCreate,
    DeviceConfigOut,
    DeviceConnectionCreate,
    DeviceConnectionOut,
    DeviceCreate,
    DeviceDocumentOut,
    DeviceInterfaceCreate,
    DeviceInterfaceOut,
    DeviceInterfaceUpdate,
    DeviceOut,
    DeviceUpdate,
)
from app.schemas.users import AuditLogOut
from app.services.audit import extract_client_ip, record_audit_log
from app.services.storage import make_document_key, read_bytes, upload_bytes

router = APIRouter(tags=["Devices, Ports & Connections"])

BUILTIN_DEVICE_TYPES = [
    {"key": "router", "label": "Router", "category": "routing", "default_ports": 4},
    {"key": "switch", "label": "Switch", "category": "switching", "default_ports": 24},
    {"key": "l2_switch", "label": "Layer 2 Switch", "category": "switching", "default_ports": 24},
    {"key": "l3_switch", "label": "Layer 3 Switch", "category": "switching", "default_ports": 24},
    {"key": "firewall", "label": "Firewall", "category": "security", "default_ports": 8},
    {"key": "server", "label": "Server", "category": "compute", "default_ports": 2},
    {"key": "computer", "label": "Computer", "category": "endpoint", "default_ports": 1},
    {"key": "laptop", "label": "Laptop", "category": "endpoint", "default_ports": 1},
    {"key": "wireless_ap", "label": "Wireless Access Point", "category": "wireless", "default_ports": 1},
    {"key": "wireless_controller", "label": "Wireless Controller", "category": "wireless", "default_ports": 4},
    {"key": "cctv_camera", "label": "CCTV Camera", "category": "iot", "default_ports": 1},
    {"key": "network_printer", "label": "Network Printer", "category": "endpoint", "default_ports": 1},
    {"key": "load_balancer", "label": "Load Balancer", "category": "adc", "default_ports": 4},
    {"key": "modem", "label": "Modem", "category": "wan", "default_ports": 2},
    {"key": "ont", "label": "ONT Device", "category": "wan", "default_ports": 4},
    {"key": "cloud", "label": "Cloud Infrastructure", "category": "external", "default_ports": 2},
    {"key": "isp", "label": "Internet Service Provider", "category": "external", "default_ports": 2},
    {"key": "nas_storage", "label": "Network Storage Device", "category": "storage", "default_ports": 2},
    {"key": "rack", "label": "Network Rack", "category": "physical", "default_ports": 0},
    {"key": "iot_device", "label": "IoT Device", "category": "iot", "default_ports": 1},
]


def _get_device(db: Session, device_id: uuid.UUID, org_id: uuid.UUID) -> Device:
    device = db.scalar(select(Device).where(Device.id == device_id, Device.organization_id == org_id))
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    return device


def _enrich_connections(db: Session, connections: list[DeviceConnection]) -> list[DeviceConnectionOut]:
    if not connections:
        return []
    device_ids = {c.source_device_id for c in connections} | {c.target_device_id for c in connections}
    iface_ids = {
        i for c in connections for i in (c.source_interface_id, c.target_interface_id) if i is not None
    }
    devices_map = {
        d.id: d.name for d in db.scalars(select(Device).where(Device.id.in_(device_ids))).all()
    }
    ifaces_map = (
        {
            iface.id: iface.port_name
            for iface in db.scalars(select(DeviceInterface).where(DeviceInterface.id.in_(iface_ids))).all()
        }
        if iface_ids
        else {}
    )
    enriched: list[DeviceConnectionOut] = []
    for c in connections:
        src_name = devices_map.get(c.source_device_id, "Unknown Device")
        dst_name = devices_map.get(c.target_device_id, "Unknown Device")
        src_port = ifaces_map.get(c.source_interface_id) if c.source_interface_id else None
        dst_port = ifaces_map.get(c.target_interface_id) if c.target_interface_id else None
        left = f"{src_name} – {src_port}" if src_port else src_name
        right = f"{dst_name} – {dst_port}" if dst_port else dst_name
        enriched.append(
            DeviceConnectionOut(
                id=c.id,
                organization_id=c.organization_id,
                diagram_id=c.diagram_id,
                source_device_id=c.source_device_id,
                source_interface_id=c.source_interface_id,
                target_device_id=c.target_device_id,
                target_interface_id=c.target_interface_id,
                connection_type=c.connection_type,
                cable_type=c.cable_type,
                cable_id=c.cable_id,
                speed_mbps=c.speed_mbps,
                label=c.label,
                verified=c.verified,
                created_at=c.created_at,
                source_device_name=src_name,
                source_port_name=src_port,
                target_device_name=dst_name,
                target_port_name=dst_port,
                path_display=f"{left} -> {right}",
            )
        )
    return enriched


@router.get("/devices/types")
def list_device_types(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    custom = list(
        db.scalars(
            select(CustomDeviceType)
            .where(CustomDeviceType.organization_id == org_id)
            .order_by(CustomDeviceType.name)
        ).all()
    )
    return {
        "builtin": BUILTIN_DEVICE_TYPES,
        "custom": [CustomDeviceTypeOut.model_validate(item) for item in custom],
    }


@router.post("/devices/types/custom", response_model=CustomDeviceTypeOut, status_code=status.HTTP_201_CREATED)
def create_custom_device_type(
    payload: CustomDeviceTypeCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    slug = re.sub(r"[^a-z0-9]+", "_", payload.name.lower()).strip("_") or "custom"
    custom = CustomDeviceType(
        organization_id=org_id,
        name=payload.name.strip(),
        slug=f"custom_{slug}",
        category=payload.category,
        icon_key=payload.icon_key,
        color=payload.color,
        default_ports_count=payload.default_ports_count,
        description=payload.description,
    )
    db.add(custom)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="device_type.created",
        resource_type="custom_device_type",
        resource_id=custom.id,
        summary=f"Created custom device type '{custom.name}'",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(custom)
    return custom


@router.delete("/devices/types/custom/{type_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_custom_device_type(
    type_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(CustomDeviceType).where(
            CustomDeviceType.id == type_id, CustomDeviceType.organization_id == org_id
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom device type not found")
    db.delete(row)
    db.commit()


@router.get("/devices", response_model=list[DeviceOut])
def list_devices(
    search: str | None = None,
    device_type: str | None = None,
    status_filter: str | None = None,
    branch_id: uuid.UUID | None = None,
    building_id: uuid.UUID | None = None,
    floor_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    stmt = select(Device).where(Device.organization_id == org_id)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            or_(
                Device.name.ilike(pattern),
                Device.hostname.ilike(pattern),
                Device.management_ip.ilike(pattern),
                Device.mac_address.ilike(pattern),
                Device.serial_number.ilike(pattern),
                Device.manufacturer.ilike(pattern),
            )
        )
    if device_type:
        stmt = stmt.where(Device.device_type == device_type)
    if status_filter:
        stmt = stmt.where(Device.status == status_filter)
    if branch_id:
        stmt = stmt.where(Device.branch_id == branch_id)
    if building_id:
        stmt = stmt.where(Device.building_id == building_id)
    if floor_id:
        stmt = stmt.where(Device.floor_id == floor_id)
    if department_id:
        stmt = stmt.where(Device.department_id == department_id)
    return list(db.scalars(stmt.order_by(Device.name)).all())


@router.post("/devices", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def create_device(
    payload: DeviceCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, org_id)
    data = payload.model_dump(exclude={"initial_port_count"})
    device = Device(
        organization_id=org_id,
        environment_mode=org.environment_mode if org else "production",
        is_demo=org.is_demo if org else False,
        **data,
    )
    db.add(device)
    db.flush()

    for idx in range(1, payload.initial_port_count + 1):
        prefix = "Gi0/" if payload.device_type in ("router", "firewall") else "Gi1/0/"
        port_name = f"{prefix}{idx}" if payload.device_type in ("router", "firewall", "switch", "l2_switch", "l3_switch") else f"eth{idx - 1}"
        db.add(
            DeviceInterface(
                organization_id=org_id,
                device_id=device.id,
                port_number=idx,
                port_name=port_name,
                status="unknown",
                mode="access",
                speed_mbps=1000,
                cable_type="ethernet",
            )
        )

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="device.created",
        resource_type="device",
        resource_id=device.id,
        summary=f"Added {device.device_type} '{device.name}' ({device.management_ip or 'no IP'})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(device)
    return device


@router.get("/devices/{device_id}")
def get_device_detail(
    device_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    device = _get_device(db, device_id, org_id)
    interfaces = list(
        db.scalars(
            select(DeviceInterface)
            .where(DeviceInterface.device_id == device.id, DeviceInterface.organization_id == org_id)
            .order_by(DeviceInterface.port_number)
        ).all()
    )
    raw_conns = list(
        db.scalars(
            select(DeviceConnection).where(
                DeviceConnection.organization_id == org_id,
                or_(
                    DeviceConnection.source_device_id == device.id,
                    DeviceConnection.target_device_id == device.id,
                ),
            )
        ).all()
    )
    documents = list(
        db.scalars(
            select(DeviceDocument)
            .where(DeviceDocument.device_id == device.id, DeviceDocument.organization_id == org_id)
            .order_by(DeviceDocument.created_at.desc())
        ).all()
    )
    configs_out: list[DeviceConfigOut] = []
    if user_has_permission(current_user, "configs:read"):
        configs = list(
            db.scalars(
                select(DeviceConfig)
                .where(DeviceConfig.device_id == device.id, DeviceConfig.organization_id == org_id)
                .order_by(DeviceConfig.created_at.desc())
            ).all()
        )
        for cfg in configs:
            configs_out.append(
                DeviceConfigOut(
                    id=cfg.id,
                    device_id=cfg.device_id,
                    config_type=cfg.config_type,
                    checksum=cfg.checksum,
                    version_tag=cfg.version_tag,
                    content=decrypt_secret(cfg.encrypted_content),
                    created_at=cfg.created_at,
                )
            )
    audit_logs = list(
        db.scalars(
            select(AuditLog)
            .where(
                AuditLog.organization_id == org_id,
                AuditLog.resource_type == "device",
                AuditLog.resource_id == str(device.id),
            )
            .order_by(AuditLog.created_at.desc())
            .limit(50)
        ).all()
    )

    return {
        "device": DeviceOut.model_validate(device),
        "interfaces": [DeviceInterfaceOut.model_validate(i) for i in interfaces],
        "connections": _enrich_connections(db, raw_conns),
        "documents": [DeviceDocumentOut.model_validate(d) for d in documents],
        "configs": configs_out,
        "audit_logs": [AuditLogOut.model_validate(a) for a in audit_logs],
    }


@router.patch("/devices/{device_id}", response_model=DeviceOut)
def update_device(
    device_id: uuid.UUID,
    payload: DeviceUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    device = _get_device(db, device_id, org_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(device, field, value)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="device.updated",
        resource_type="device",
        resource_id=device.id,
        summary=f"Updated device '{device.name}'",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(device)
    return device


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(
    device_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    device = _get_device(db, device_id, org_id)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="device.deleted",
        resource_type="device",
        resource_id=device.id,
        summary=f"Deleted device '{device.name}'",
        ip_address=extract_client_ip(request),
    )
    db.delete(device)
    db.commit()


@router.get("/devices/{device_id}/interfaces", response_model=list[DeviceInterfaceOut])
def list_device_interfaces(
    device_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    _get_device(db, device_id, org_id)
    return list(
        db.scalars(
            select(DeviceInterface)
            .where(DeviceInterface.device_id == device_id, DeviceInterface.organization_id == org_id)
            .order_by(DeviceInterface.port_number)
        ).all()
    )


@router.post("/devices/{device_id}/interfaces", response_model=DeviceInterfaceOut, status_code=status.HTTP_201_CREATED)
def create_device_interface(
    device_id: uuid.UUID,
    payload: DeviceInterfaceCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    device = _get_device(db, device_id, org_id)
    iface = DeviceInterface(
        organization_id=org_id,
        device_id=device.id,
        last_status_change=datetime.now(UTC),
        **payload.model_dump(),
    )
    db.add(iface)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="interface.created",
        resource_type="device",
        resource_id=device.id,
        summary=f"Added port {iface.port_name} to {device.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(iface)
    return iface


@router.patch("/devices/{device_id}/interfaces/{interface_id}", response_model=DeviceInterfaceOut)
def update_device_interface(
    device_id: uuid.UUID,
    interface_id: uuid.UUID,
    payload: DeviceInterfaceUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    iface = db.scalar(
        select(DeviceInterface).where(
            DeviceInterface.id == interface_id,
            DeviceInterface.device_id == device_id,
            DeviceInterface.organization_id == org_id,
        )
    )
    if not iface:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interface not found")
    data = payload.model_dump(exclude_unset=True)
    if "status" in data and data["status"] != iface.status:
        iface.last_status_change = datetime.now(UTC)
    for field, value in data.items():
        setattr(iface, field, value)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="interface.updated",
        resource_type="device",
        resource_id=device_id,
        summary=f"Updated port {iface.port_name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(iface)
    return iface


@router.delete("/devices/{device_id}/interfaces/{interface_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device_interface(
    device_id: uuid.UUID,
    interface_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    iface = db.scalar(
        select(DeviceInterface).where(
            DeviceInterface.id == interface_id,
            DeviceInterface.device_id == device_id,
            DeviceInterface.organization_id == org_id,
        )
    )
    if not iface:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interface not found")
    db.delete(iface)
    db.commit()


@router.get("/connections", response_model=list[DeviceConnectionOut])
def list_connections(
    diagram_id: uuid.UUID | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    stmt = select(DeviceConnection).where(DeviceConnection.organization_id == org_id)
    if diagram_id:
        stmt = stmt.where(DeviceConnection.diagram_id == diagram_id)
    rows = list(db.scalars(stmt.order_by(DeviceConnection.created_at.desc())).all())
    return _enrich_connections(db, rows)


@router.post("/connections", response_model=DeviceConnectionOut, status_code=status.HTTP_201_CREATED)
def create_connection(
    payload: DeviceConnectionCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    if payload.source_device_id == payload.target_device_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot connect a device to itself")
    src = _get_device(db, payload.source_device_id, org_id)
    dst = _get_device(db, payload.target_device_id, org_id)

    conn = DeviceConnection(organization_id=org_id, **payload.model_dump())
    db.add(conn)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="connection.created",
        resource_type="connection",
        resource_id=conn.id,
        summary=f"Connected {src.name} to {dst.name} ({conn.connection_type})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return _enrich_connections(db, [conn])[0]


@router.delete("/connections/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_connection(
    connection_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    conn = db.scalar(
        select(DeviceConnection).where(
            DeviceConnection.id == connection_id, DeviceConnection.organization_id == org_id
        )
    )
    if not conn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="connection.deleted",
        resource_type="connection",
        resource_id=conn.id,
        summary=f"Removed connection {conn.id}",
        ip_address=extract_client_ip(request),
    )
    db.delete(conn)
    db.commit()


@router.post("/devices/{device_id}/documents", response_model=DeviceDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_device_document(
    device_id: uuid.UUID,
    request: Request,
    title: str = Form(...),
    notes: str | None = Form(default=None),
    file: UploadFile = File(...),
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    device = _get_device(db, device_id, org_id)
    content = await file.read()
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="File exceeds 15 MB limit")

    settings = get_settings()
    key = make_document_key(org_id, device.id, file.filename or "document.bin")
    storage_key = upload_bytes(
        settings.S3_BUCKET_DOCUMENTS,
        key,
        content,
        file.content_type or "application/octet-stream",
    )
    doc = DeviceDocument(
        organization_id=org_id,
        device_id=device.id,
        uploaded_by_id=current_user.id,
        title=title.strip(),
        file_name=file.filename or "document.bin",
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
        storage_key=storage_key,
        notes=notes,
    )
    db.add(doc)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="device.document_uploaded",
        resource_type="device",
        resource_id=device.id,
        summary=f"Uploaded document '{doc.title}' to {device.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/devices/{device_id}/documents/{doc_id}/download")
def download_device_document(
    device_id: uuid.UUID,
    doc_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    doc = db.scalar(
        select(DeviceDocument).where(
            DeviceDocument.id == doc_id,
            DeviceDocument.device_id == device_id,
            DeviceDocument.organization_id == org_id,
        )
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    data = read_bytes(doc.storage_key)
    if data is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file unavailable")
    return Response(
        content=data,
        media_type=doc.content_type,
        headers={"Content-Disposition": f'attachment; filename="{doc.file_name}"'},
    )


@router.post("/devices/{device_id}/configs", response_model=DeviceConfigOut, status_code=status.HTTP_201_CREATED)
def save_device_config_snapshot(
    device_id: uuid.UUID,
    payload: DeviceConfigCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:propose")),
    db: Session = Depends(get_db),
):
    device = _get_device(db, device_id, org_id)
    checksum = hashlib.sha256(payload.content.encode("utf-8")).hexdigest()
    cfg = DeviceConfig(
        organization_id=org_id,
        device_id=device.id,
        config_type=payload.config_type,
        encrypted_content=encrypt_secret(payload.content),
        checksum=checksum,
        version_tag=payload.version_tag,
        created_by_id=current_user.id,
    )
    device.last_config_update = datetime.now(UTC)
    db.add(cfg)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="device.config_snapshot",
        resource_type="device",
        resource_id=device.id,
        summary=f"Saved {payload.config_type} config snapshot ({payload.version_tag}) for {device.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(cfg)
    return DeviceConfigOut(
        id=cfg.id,
        device_id=cfg.device_id,
        config_type=cfg.config_type,
        checksum=cfg.checksum,
        version_tag=cfg.version_tag,
        content=payload.content,
        created_at=cfg.created_at,
    )
