import ipaddress
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import require_permission, resolve_organization_id
from app.core.security import encrypt_secret
from app.db.session import get_db
from app.models.device import Device, DeviceConnection, DeviceInterface
from app.models.diagram import DiagramVersion, NetworkDiagram
from app.models.operations import (
    DiscoveredNeighbor,
    DiscoveryRun,
    DiscoveryScope,
)
from app.models.organization import Organization
from app.models.user import User
from app.schemas.diagram import DiagramOut
from app.schemas.operations import (
    DiscoveredDevicePayload,
    DiscoveredNeighborPayload,
    DiscoveryIngestPayload,
    DiscoveryRunOut,
    DiscoveryScopeCreate,
    DiscoveryScopeOut,
)
from app.services.audit import extract_client_ip, record_audit_log
from app.services.topology_graph import generate_layout_positions
from app.services.vendors import list_vendor_adapters, resolve_vendor_adapter

router = APIRouter(prefix="/discovery", tags=["Automatic Network Discovery & Vendors"])


@router.get("/vendors")
def get_supported_vendors(_: User = Depends(require_permission("devices:read"))):
    return {"vendors": list_vendor_adapters()}


@router.get("/vendors/match")
def match_vendor_capabilities(
    manufacturer: str | None = None,
    _: User = Depends(require_permission("devices:read")),
):
    return {"adapter": resolve_vendor_adapter(manufacturer)}


@router.get("/scopes", response_model=list[DiscoveryScopeOut])
def list_discovery_scopes(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(DiscoveryScope)
            .where(DiscoveryScope.organization_id == org_id)
            .order_by(DiscoveryScope.name)
        ).all()
    )


@router.post("/scopes", response_model=DiscoveryScopeOut, status_code=status.HTTP_201_CREATED)
def create_discovery_scope(
    payload: DiscoveryScopeCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("discovery:run")),
    db: Session = Depends(get_db),
):
    normalized_cidrs: list[str] = []
    for raw in payload.cidr_ranges:
        try:
            net = ipaddress.ip_network(raw.strip(), strict=False)
            normalized_cidrs.append(str(net))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid CIDR range '{raw}': {exc}",
            ) from exc

    scope = DiscoveryScope(
        organization_id=org_id,
        collector_id=payload.collector_id,
        branch_id=payload.branch_id,
        name=payload.name.strip(),
        cidr_ranges=normalized_cidrs,
        protocols=payload.protocols,
        schedule_cron=payload.schedule_cron,
        is_authorized=payload.is_authorized,
        snmpv3_username_encrypted=encrypt_secret(payload.snmpv3_username) if payload.snmpv3_username else None,
        snmpv3_auth_protocol=payload.snmpv3_auth_protocol,
        snmpv3_priv_protocol=payload.snmpv3_priv_protocol,
    )
    db.add(scope)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="discovery.scope_created",
        resource_type="discovery_scope",
        resource_id=scope.id,
        summary=f"Created authorized discovery scope '{scope.name}' ({', '.join(normalized_cidrs)})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(scope)
    return scope


@router.delete("/scopes/{scope_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_discovery_scope(
    scope_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("discovery:run")),
    db: Session = Depends(get_db),
):
    scope = db.scalar(
        select(DiscoveryScope).where(DiscoveryScope.id == scope_id, DiscoveryScope.organization_id == org_id)
    )
    if not scope:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discovery scope not found")
    db.delete(scope)
    db.commit()


@router.get("/runs", response_model=list[DiscoveryRunOut])
def list_discovery_runs(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(DiscoveryRun)
            .options(joinedload(DiscoveryRun.neighbors))
            .where(DiscoveryRun.organization_id == org_id)
            .order_by(DiscoveryRun.created_at.desc())
            .limit(30)
        )
        .unique()
        .all()
    )


@router.post("/scopes/{scope_id}/run", response_model=DiscoveryRunOut, status_code=status.HTTP_201_CREATED)
def trigger_discovery_run(
    scope_id: uuid.UUID,
    request: Request,
    run_lab_scan: bool = False,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("discovery:run")),
    db: Session = Depends(get_db),
):
    scope = db.scalar(
        select(DiscoveryScope).where(DiscoveryScope.id == scope_id, DiscoveryScope.organization_id == org_id)
    )
    if not scope:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discovery scope not found")
    if not scope.is_authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Discovery scope is not authorized by organization administrator",
        )

    org = db.get(Organization, org_id)
    run = DiscoveryRun(
        organization_id=org_id,
        scope_id=scope.id,
        collector_id=scope.collector_id,
        triggered_by_id=current_user.id,
        status="queued",
        progress_percent=0,
    )
    db.add(run)
    db.flush()

    # In Isolated Lab Mode, allow instant synthetic lab scan only when explicitly requested
    if run_lab_scan:
        if not org or org.environment_mode != "lab":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Simulated lab scan is strictly restricted to Isolated Lab workspaces",
            )
        _run_isolated_lab_discovery(db, org_id, scope, run)

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="discovery.triggered",
        resource_type="discovery_run",
        resource_id=run.id,
        summary=f"Triggered discovery for scope '{scope.name}'",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return db.scalar(
        select(DiscoveryRun).options(joinedload(DiscoveryRun.neighbors)).where(DiscoveryRun.id == run.id)
    )


def _run_isolated_lab_discovery(
    db: Session,
    org_id: uuid.UUID,
    scope: DiscoveryScope,
    run: DiscoveryRun,
) -> None:
    """Populate realistic lab discovery data solely for isolated lab workspaces."""
    base_ip = "10.250.0"
    try:
        net = ipaddress.ip_network(scope.cidr_ranges[0], strict=False)
        if net.version == 4:
            octets = str(net.network_address).split(".")
            base_ip = ".".join(octets[:3])
    except Exception:
        pass

    lab_payload = DiscoveryIngestPayload(
        devices=[
            DiscoveredDevicePayload(
                name="Lab Discovered Edge Router",
                hostname="lab-edge-rtr-01",
                device_type="router",
                manufacturer="Cisco",
                model_number="ISR 4331",
                management_ip=f"{base_ip}.1",
                mac_address="00:50:56:BB:01:01",
                os_name="IOS-XE",
                firmware_version="17.9.4",
                status="online",
                interfaces=[
                    {"port_number": 1, "port_name": "GigabitEthernet0/0/1", "status": "up", "speed_mbps": 1000}
                ],
            ),
            DiscoveredDevicePayload(
                name="Lab Discovered Dist Switch",
                hostname="lab-dist-sw-01",
                device_type="l3_switch",
                manufacturer="Aruba",
                model_number="6300M",
                management_ip=f"{base_ip}.2",
                mac_address="00:50:56:BB:02:02",
                os_name="ArubaOS-CX",
                firmware_version="10.12",
                status="online",
                interfaces=[
                    {"port_number": 24, "port_name": "1/1/24", "status": "up", "speed_mbps": 10000}
                ],
            ),
        ],
        neighbors=[
            DiscoveredNeighborPayload(
                local_hostname="lab-edge-rtr-01",
                local_port="GigabitEthernet0/0/1",
                remote_hostname="lab-dist-sw-01",
                remote_ip=f"{base_ip}.2",
                remote_port="1/1/24",
                protocol="lldp",
                verified=True,
            ),
            DiscoveredNeighborPayload(
                local_hostname="lab-dist-sw-01",
                local_port="1/1/2",
                remote_hostname="unmapped-host-99",
                remote_ip=f"{base_ip}.99",
                remote_port=None,
                protocol="cdp",
                verified=False,
                confidence_note="Remote port missing in CDP advertisement — verify manually",
            ),
        ],
    )

    existing_devices = list(db.scalars(select(Device).where(Device.organization_id == org_id)).all())
    by_ip = {d.management_ip: d for d in existing_devices if d.management_ip}
    by_host = {(d.hostname or d.name).lower(): d for d in existing_devices}
    new_count = 0

    for item in lab_payload.devices:
        match = by_ip.get(item.management_ip) or by_host.get(item.hostname.lower())
        if not match:
            match = Device(
                organization_id=org_id,
                branch_id=scope.branch_id,
                name=item.name,
                hostname=item.hostname,
                device_type=item.device_type,
                manufacturer=item.manufacturer,
                model_number=item.model_number,
                management_ip=item.management_ip,
                mac_address=item.mac_address,
                os_name=item.os_name,
                firmware_version=item.firmware_version,
                status=item.status,
                environment_mode="lab",
                is_demo=True,
            )
            db.add(match)
            db.flush()
            new_count += 1
        by_host[(match.hostname or match.name).lower()] = match

        existing_ports = {
            i.port_name for i in db.scalars(select(DeviceInterface).where(DeviceInterface.device_id == match.id)).all()
        }
        for idx, iface in enumerate(item.interfaces, start=1):
            if iface["port_name"] not in existing_ports:
                db.add(
                    DeviceInterface(
                        organization_id=org_id,
                        device_id=match.id,
                        port_number=iface.get("port_number", idx),
                        port_name=iface["port_name"],
                        status=iface.get("status", "up"),
                        speed_mbps=iface.get("speed_mbps", 1000),
                    )
                )

    unverified = 0
    for n in lab_payload.neighbors:
        ldev = by_host.get(n.local_hostname.lower())
        rdev = by_host.get(n.remote_hostname.lower())
        complete = bool(ldev and rdev and n.local_port and n.remote_port and n.verified)
        if not complete:
            unverified += 1
        db.add(
            DiscoveredNeighbor(
                organization_id=org_id,
                discovery_run_id=run.id,
                local_device_id=ldev.id if ldev else None,
                remote_device_id=rdev.id if rdev else None,
                local_hostname=n.local_hostname,
                local_port=n.local_port,
                remote_hostname=n.remote_hostname,
                remote_ip=n.remote_ip,
                remote_port=n.remote_port,
                protocol=n.protocol,
                verification_status="verified" if complete else "needs_verification",
                confidence_note=n.confidence_note,
            )
        )

    run.status = "completed"
    run.progress_percent = 100
    run.discovered_devices_count = len(lab_payload.devices)
    run.new_devices_count = new_count
    run.unverified_links_count = unverified
    run.started_at = datetime.now(UTC)
    run.completed_at = datetime.now(UTC)
    run.summary_json = {"mode": "isolated_lab", "new_devices": new_count}
    scope.last_run_at = datetime.now(UTC)


@router.post("/neighbors/{neighbor_id}/verify")
def verify_discovered_neighbor(
    neighbor_id: uuid.UUID,
    decision: str,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("discovery:run")),
    db: Session = Depends(get_db),
):
    if decision not in ("verified", "dismissed"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Decision must be verified or dismissed")
    row = db.scalar(
        select(DiscoveredNeighbor).where(
            DiscoveredNeighbor.id == neighbor_id,
            DiscoveredNeighbor.organization_id == org_id,
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Neighbor record not found")
    row.verification_status = decision

    if decision == "verified" and row.local_device_id and row.remote_device_id:
        existing = db.scalar(
            select(DeviceConnection).where(
                DeviceConnection.organization_id == org_id,
                DeviceConnection.source_device_id == row.local_device_id,
                DeviceConnection.target_device_id == row.remote_device_id,
            )
        )
        if not existing:
            db.add(
                DeviceConnection(
                    organization_id=org_id,
                    source_device_id=row.local_device_id,
                    target_device_id=row.remote_device_id,
                    connection_type="ethernet",
                    label=f"{row.protocol.upper()} ({row.local_port or '?'} -> {row.remote_port or '?'})",
                    verified=True,
                )
            )
    db.commit()
    return {"id": str(row.id), "verification_status": row.verification_status}


@router.post("/runs/{run_id}/generate-topology", response_model=DiagramOut, status_code=status.HTTP_201_CREATED)
def generate_topology_from_discovery(
    run_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("diagrams:write")),
    db: Session = Depends(get_db),
):
    run = db.scalar(
        select(DiscoveryRun)
        .options(joinedload(DiscoveryRun.neighbors))
        .where(DiscoveryRun.id == run_id, DiscoveryRun.organization_id == org_id)
    )
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discovery run not found")

    dev_ids = {
        str(did)
        for n in run.neighbors
        for did in (n.local_device_id, n.remote_device_id)
        if did is not None
    }
    if not dev_ids:
        devices = list(db.scalars(select(Device).where(Device.organization_id == org_id)).all())
    else:
        devices = list(
            db.scalars(
                select(Device).where(Device.id.in_([uuid.UUID(x) for x in dev_ids]))
            ).all()
        )

    links = [
        (str(n.local_device_id), str(n.remote_device_id))
        for n in run.neighbors
        if n.local_device_id and n.remote_device_id and n.verification_status != "dismissed"
    ]
    positions = generate_layout_positions([str(d.id) for d in devices], links)

    nodes = [
        {
            "id": str(d.id),
            "type": "networkDevice",
            "position": positions.get(str(d.id), {"x": 150, "y": 150}),
            "data": {
                "deviceId": str(d.id),
                "label": d.name,
                "hostname": d.hostname,
                "deviceType": d.device_type,
                "ip": d.management_ip,
                "status": d.status,
                "isDemo": d.is_demo,
            },
        }
        for d in devices
    ]
    edges = [
        {
            "id": f"disc-{n.id}",
            "source": str(n.local_device_id),
            "target": str(n.remote_device_id),
            "type": "networkConnection",
            "data": {
                "connectionType": "ethernet",
                "label": f"{n.protocol.upper()} ({n.verification_status})",
                "sourcePort": n.local_port or "",
                "targetPort": n.remote_port or "",
            },
        }
        for n in run.neighbors
        if n.local_device_id and n.remote_device_id and n.verification_status != "dismissed"
    ]

    diagram = NetworkDiagram(
        organization_id=org_id,
        created_by_id=current_user.id,
        name=f"Auto-Discovered Topology ({datetime.now(UTC).strftime('%Y-%m-%d %H:%M')})",
        description=f"Generated from discovery run {run.id}",
        diagram_type="logical",
        nodes_json=nodes,
        edges_json=edges,
        viewport_json={"x": 0, "y": 0, "zoom": 0.9},
        current_version=1,
    )
    db.add(diagram)
    db.flush()
    db.add(
        DiagramVersion(
            organization_id=org_id,
            diagram_id=diagram.id,
            version_number=1,
            change_note="Auto-generated from discovery run",
            nodes_json=nodes,
            edges_json=edges,
            viewport_json=diagram.viewport_json,
            created_by_id=current_user.id,
        )
    )
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="discovery.topology_generated",
        resource_type="diagram",
        resource_id=diagram.id,
        summary=f"Generated topology diagram from discovery run {run.id}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(diagram)
    return diagram


@router.get("/runs/{run_id}/compare-diagram/{diagram_id}")
def compare_discovery_with_diagram(
    run_id: uuid.UUID,
    diagram_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("diagrams:read")),
    db: Session = Depends(get_db),
):
    run = db.scalar(
        select(DiscoveryRun)
        .options(joinedload(DiscoveryRun.neighbors))
        .where(DiscoveryRun.id == run_id, DiscoveryRun.organization_id == org_id)
    )
    diagram = db.scalar(
        select(NetworkDiagram).where(
            NetworkDiagram.id == diagram_id, NetworkDiagram.organization_id == org_id
        )
    )
    if not run or not diagram:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discovery run or diagram not found")

    diagram_device_ids = {
        str(n.get("data", {}).get("deviceId") or n.get("id")) for n in (diagram.nodes_json or [])
    }
    discovered_device_ids = {
        str(did)
        for n in run.neighbors
        for did in (n.local_device_id, n.remote_device_id)
        if did is not None
    }
    diagram_links = {
        tuple(sorted([str(e.get("source")), str(e.get("target"))]))
        for e in (diagram.edges_json or [])
    }
    discovered_links = {
        tuple(sorted([str(n.local_device_id), str(n.remote_device_id)]))
        for n in run.neighbors
        if n.local_device_id and n.remote_device_id
    }

    return {
        "diagram_name": diagram.name,
        "missing_from_diagram_device_ids": sorted(discovered_device_ids - diagram_device_ids),
        "not_seen_in_discovery_device_ids": sorted(diagram_device_ids - discovered_device_ids),
        "undocumented_links": [list(edge) for edge in sorted(discovered_links - diagram_links)],
        "missing_documented_links": [list(edge) for edge in sorted(diagram_links - discovered_links)],
    }
