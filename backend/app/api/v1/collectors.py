import hashlib
import secrets
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.rbac import require_permission, resolve_organization_id
from app.core.security import encrypt_secret
from app.db.session import get_db
from app.models.device import Device, DeviceInterface
from app.models.operations import (
    DeviceCredential,
    DiscoveredNeighbor,
    DiscoveryRun,
    DiscoveryScope,
    NetworkCollector,
    TroubleshootingTask,
)
from app.models.organization import Organization
from app.models.user import User
from app.schemas.operations import (
    CollectorCreate,
    CollectorCreatedOut,
    CollectorHeartbeatRequest,
    CollectorOut,
    DeviceCredentialStatusOut,
    DeviceCredentialUpsert,
    DiscoveryIngestPayload,
    TroubleshootingResultSubmit,
)
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(tags=["Local Network Collectors & Vault"])


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def authenticate_collector(
    x_collector_id: str | None = Header(default=None),
    x_collector_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> NetworkCollector:
    if not x_collector_id or not x_collector_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing collector authentication headers",
        )
    collector = db.scalar(
        select(NetworkCollector).where(NetworkCollector.agent_identifier == x_collector_id)
    )
    if not collector or not secrets.compare_digest(collector.token_hash, _hash_token(x_collector_token)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid collector identifier or token",
        )
    return collector


@router.get("/collectors", response_model=list[CollectorOut])
def list_collectors(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(NetworkCollector)
            .where(NetworkCollector.organization_id == org_id)
            .order_by(NetworkCollector.name)
        ).all()
    )


@router.post("/collectors", response_model=CollectorCreatedOut, status_code=status.HTTP_201_CREATED)
def register_collector(
    payload: CollectorCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("org:write")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, org_id)
    env_mode = payload.environment_mode or (org.environment_mode if org else "production")
    raw_token = f"nxc_{secrets.token_urlsafe(32)}"
    agent_id = f"col-{uuid.uuid4().hex[:10]}"

    collector = NetworkCollector(
        organization_id=org_id,
        branch_id=payload.branch_id,
        name=payload.name.strip(),
        agent_identifier=agent_id,
        token_hash=_hash_token(raw_token),
        token_prefix=raw_token[:12],
        status="offline",
        environment_mode=env_mode,
        is_demo=env_mode == "lab",
        capabilities_json=payload.capabilities,
    )
    db.add(collector)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="collector.registered",
        resource_type="collector",
        resource_id=collector.id,
        summary=f"Registered Local Collector '{collector.name}' ({agent_id}) in {env_mode} mode",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(collector)
    return CollectorCreatedOut(
        id=collector.id,
        organization_id=collector.organization_id,
        branch_id=collector.branch_id,
        name=collector.name,
        agent_identifier=collector.agent_identifier,
        token_prefix=collector.token_prefix,
        plaintext_token=raw_token,
        status=collector.status,
        environment_mode=collector.environment_mode,
        is_demo=collector.is_demo,
        created_at=collector.created_at,
    )


@router.post("/collectors/{collector_id}/rotate-token", response_model=CollectorCreatedOut)
def rotate_collector_token(
    collector_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("org:write")),
    db: Session = Depends(get_db),
):
    collector = db.scalar(
        select(NetworkCollector).where(
            NetworkCollector.id == collector_id, NetworkCollector.organization_id == org_id
        )
    )
    if not collector:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collector not found")
    raw_token = f"nxc_{secrets.token_urlsafe(32)}"
    collector.token_hash = _hash_token(raw_token)
    collector.token_prefix = raw_token[:12]
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="collector.token_rotated",
        resource_type="collector",
        resource_id=collector.id,
        summary=f"Rotated auth token for collector '{collector.name}'",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(collector)
    return CollectorCreatedOut(
        id=collector.id,
        organization_id=collector.organization_id,
        branch_id=collector.branch_id,
        name=collector.name,
        agent_identifier=collector.agent_identifier,
        token_prefix=collector.token_prefix,
        plaintext_token=raw_token,
        status=collector.status,
        environment_mode=collector.environment_mode,
        is_demo=collector.is_demo,
        created_at=collector.created_at,
    )


@router.delete("/collectors/{collector_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collector(
    collector_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("org:write")),
    db: Session = Depends(get_db),
):
    collector = db.scalar(
        select(NetworkCollector).where(
            NetworkCollector.id == collector_id, NetworkCollector.organization_id == org_id
        )
    )
    if not collector:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collector not found")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="collector.deleted",
        resource_type="collector",
        resource_id=collector.id,
        summary=f"Removed collector '{collector.name}'",
        ip_address=extract_client_ip(request),
    )
    db.delete(collector)
    db.commit()


# --- Outbound Collector Agent Endpoints ---


@router.post("/collectors/agent/heartbeat", response_model=CollectorOut)
def collector_heartbeat(
    payload: CollectorHeartbeatRequest,
    collector: NetworkCollector = Depends(authenticate_collector),
    db: Session = Depends(get_db),
):
    collector.status = "online"
    collector.host_ip = payload.host_ip or collector.host_ip
    collector.host_os = payload.host_os or collector.host_os
    collector.agent_version = payload.agent_version
    collector.queued_offline_events = payload.queued_offline_events
    collector.last_heartbeat_at = datetime.now(UTC)
    if payload.capabilities is not None:
        collector.capabilities_json = payload.capabilities
    db.commit()
    db.refresh(collector)
    return collector


@router.get("/collectors/agent/tasks")
def fetch_collector_tasks(
    collector: NetworkCollector = Depends(authenticate_collector),
    db: Session = Depends(get_db),
):
    runs = list(
        db.scalars(
            select(DiscoveryRun).where(
                DiscoveryRun.organization_id == collector.organization_id,
                DiscoveryRun.status == "queued",
                or_(DiscoveryRun.collector_id == collector.id, DiscoveryRun.collector_id.is_(None)),
            )
        ).all()
    )
    scopes = {
        s.id: s
        for s in db.scalars(
            select(DiscoveryScope).where(DiscoveryScope.organization_id == collector.organization_id)
        ).all()
    }
    discovery_tasks = []
    for run in runs:
        scope = scopes.get(run.scope_id)
        if not scope or not scope.is_authorized:
            continue
        run.status = "running"
        run.collector_id = collector.id
        run.started_at = datetime.now(UTC)
        run.progress_percent = 15
        discovery_tasks.append(
            {
                "run_id": str(run.id),
                "scope_name": scope.name,
                "cidr_ranges": scope.cidr_ranges,
                "protocols": scope.protocols,
                "environment_mode": collector.environment_mode,
            }
        )

    trouble_tasks = list(
        db.scalars(
            select(TroubleshootingTask).where(
                TroubleshootingTask.organization_id == collector.organization_id,
                TroubleshootingTask.status == "queued",
                or_(
                    TroubleshootingTask.collector_id == collector.id,
                    TroubleshootingTask.collector_id.is_(None),
                ),
            )
        ).all()
    )
    trouble_payload = []
    for t in trouble_tasks:
        t.status = "running"
        t.collector_id = collector.id
        trouble_payload.append(
            {
                "task_id": str(t.id),
                "operation": t.operation,
                "target": t.target,
                "environment_mode": collector.environment_mode,
            }
        )

    db.commit()
    return {"discovery_runs": discovery_tasks, "troubleshooting_tasks": trouble_payload}


@router.post("/collectors/agent/discovery/{run_id}/ingest")
def ingest_discovery_results(
    run_id: uuid.UUID,
    payload: DiscoveryIngestPayload,
    collector: NetworkCollector = Depends(authenticate_collector),
    db: Session = Depends(get_db),
):
    run = db.scalar(
        select(DiscoveryRun).where(
            DiscoveryRun.id == run_id,
            DiscoveryRun.organization_id == collector.organization_id,
        )
    )
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discovery run not found")

    if payload.error_message:
        run.status = "failed"
        run.error_message = payload.error_message
        run.completed_at = datetime.now(UTC)
        db.commit()
        return {"status": "failed"}

    existing_devices = list(
        db.scalars(select(Device).where(Device.organization_id == collector.organization_id)).all()
    )
    by_ip = {d.management_ip: d for d in existing_devices if d.management_ip}
    by_hostname = {(d.hostname or d.name).lower(): d for d in existing_devices}

    new_count = 0
    seen_device_ids: set[uuid.UUID] = set()
    device_lookup: dict[str, Device] = dict(by_hostname)

    for item in payload.devices:
        match = (item.management_ip and by_ip.get(item.management_ip)) or by_hostname.get(
            (item.hostname or item.name).lower()
        )
        if not match:
            match = Device(
                organization_id=collector.organization_id,
                branch_id=collector.branch_id,
                name=item.name,
                hostname=item.hostname or item.name,
                device_type=item.device_type,
                manufacturer=item.manufacturer,
                model_number=item.model_number,
                management_ip=item.management_ip,
                mac_address=item.mac_address,
                os_name=item.os_name,
                firmware_version=item.firmware_version,
                status=item.status,
                environment_mode=collector.environment_mode,
                is_demo=collector.is_demo,
            )
            db.add(match)
            db.flush()
            new_count += 1
        else:
            match.status = item.status
            if item.firmware_version:
                match.firmware_version = item.firmware_version
            if item.manufacturer and not match.manufacturer:
                match.manufacturer = item.manufacturer

        seen_device_ids.add(match.id)
        device_lookup[(match.hostname or match.name).lower()] = match

        existing_ports = {
            i.port_name: i
            for i in db.scalars(
                select(DeviceInterface).where(DeviceInterface.device_id == match.id)
            ).all()
        }
        for idx, iface in enumerate(item.interfaces, start=1):
            pname = iface.get("port_name") or f"eth{idx}"
            if pname not in existing_ports:
                db.add(
                    DeviceInterface(
                        organization_id=collector.organization_id,
                        device_id=match.id,
                        port_number=iface.get("port_number", idx),
                        port_name=pname,
                        status=iface.get("status", "up"),
                        mac_address=iface.get("mac_address"),
                        ip_address=iface.get("ip_address"),
                        speed_mbps=iface.get("speed_mbps", 1000),
                    )
                )

    disconnected_count = sum(
        1 for d in existing_devices if d.status == "online" and d.id not in seen_device_ids
    )

    unverified_count = 0
    for n in payload.neighbors:
        local_dev = device_lookup.get(n.local_hostname.lower())
        remote_dev = device_lookup.get(n.remote_hostname.lower())
        is_complete = bool(local_dev and remote_dev and n.local_port and n.remote_port and n.verified)
        ver_status = "verified" if is_complete else "needs_verification"
        if ver_status == "needs_verification":
            unverified_count += 1

        db.add(
            DiscoveredNeighbor(
                organization_id=collector.organization_id,
                discovery_run_id=run.id,
                local_device_id=local_dev.id if local_dev else None,
                remote_device_id=remote_dev.id if remote_dev else None,
                local_hostname=n.local_hostname,
                local_port=n.local_port,
                remote_hostname=n.remote_hostname,
                remote_ip=n.remote_ip,
                remote_port=n.remote_port,
                protocol=n.protocol,
                verification_status=ver_status,
                confidence_note=n.confidence_note
                or (None if is_complete else "Incomplete port or unmapped neighbor — verify manually"),
            )
        )

    run.status = "completed"
    run.progress_percent = 100
    run.discovered_devices_count = len(payload.devices)
    run.new_devices_count = new_count
    run.disconnected_devices_count = disconnected_count
    run.unverified_links_count = unverified_count
    run.completed_at = datetime.now(UTC)
    run.summary_json = {
        "discovered_hostnames": [d.name for d in payload.devices],
        "new_devices": new_count,
        "unverified_links": unverified_count,
    }

    scope = db.get(DiscoveryScope, run.scope_id)
    if scope:
        scope.last_run_at = datetime.now(UTC)

    record_audit_log(
        db,
        actor_email=f"collector:{collector.agent_identifier}",
        organization_id=collector.organization_id,
        action="discovery.completed",
        resource_type="discovery_run",
        resource_id=run.id,
        summary=f"Discovery completed via {collector.name}: {len(payload.devices)} devices ({new_count} new)",
    )
    db.commit()
    return {"status": "completed", "new_devices": new_count, "unverified_links": unverified_count}


@router.post("/collectors/agent/troubleshooting/{task_id}/result")
def submit_troubleshooting_result(
    task_id: uuid.UUID,
    payload: TroubleshootingResultSubmit,
    collector: NetworkCollector = Depends(authenticate_collector),
    db: Session = Depends(get_db),
):
    task = db.scalar(
        select(TroubleshootingTask).where(
            TroubleshootingTask.id == task_id,
            TroubleshootingTask.organization_id == collector.organization_id,
        )
    )
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    task.status = payload.status
    task.output_text = payload.output_text
    task.result_json = payload.result_json
    task.completed_at = datetime.now(UTC)
    db.commit()
    return {"status": task.status}


# --- Encrypted Device Credential Vault (Never exposes plaintext secrets!) ---


@router.get("/devices/{device_id}/credentials/status", response_model=DeviceCredentialStatusOut)
def get_device_credential_status(
    device_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    cred = db.scalar(
        select(DeviceCredential).where(
            DeviceCredential.device_id == device_id,
            DeviceCredential.organization_id == org_id,
        )
    )
    if not cred:
        return DeviceCredentialStatusOut(configured=False)
    return DeviceCredentialStatusOut(
        configured=True,
        protocol=cred.protocol,
        ssh_port=cred.ssh_port,
        has_password=bool(cred.password_encrypted),
        has_private_key=bool(cred.private_key_encrypted),
        snmp_version=cred.snmp_version,
        vendor_driver=cred.vendor_driver,
    )


@router.put("/devices/{device_id}/credentials", response_model=DeviceCredentialStatusOut)
def upsert_device_credentials(
    device_id: uuid.UUID,
    payload: DeviceCredentialUpsert,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:propose")),
    db: Session = Depends(get_db),
):
    dev = db.scalar(select(Device).where(Device.id == device_id, Device.organization_id == org_id))
    if not dev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    cred = db.scalar(
        select(DeviceCredential).where(
            DeviceCredential.device_id == dev.id,
            DeviceCredential.organization_id == org_id,
        )
    )
    if not cred:
        cred = DeviceCredential(
            organization_id=org_id,
            device_id=dev.id,
            username_encrypted=encrypt_secret(payload.username),
        )
        db.add(cred)
    else:
        cred.username_encrypted = encrypt_secret(payload.username)

    cred.protocol = payload.protocol
    cred.ssh_port = payload.ssh_port
    cred.snmp_version = payload.snmp_version
    cred.vendor_driver = payload.vendor_driver
    if payload.password:
        cred.password_encrypted = encrypt_secret(payload.password)
    if payload.private_key:
        cred.private_key_encrypted = encrypt_secret(payload.private_key)
    if payload.enable_secret:
        cred.enable_secret_encrypted = encrypt_secret(payload.enable_secret)
    if payload.snmp_v3_user:
        cred.snmp_v3_user_encrypted = encrypt_secret(payload.snmp_v3_user)
    if payload.snmp_v3_auth:
        cred.snmp_v3_auth_encrypted = encrypt_secret(payload.snmp_v3_auth)
    if payload.snmp_v3_priv:
        cred.snmp_v3_priv_encrypted = encrypt_secret(payload.snmp_v3_priv)

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="device.credentials_updated",
        resource_type="device",
        resource_id=dev.id,
        summary=f"Updated encrypted SSH/SNMP credentials for {dev.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(cred)
    return DeviceCredentialStatusOut(
        configured=True,
        protocol=cred.protocol,
        ssh_port=cred.ssh_port,
        has_password=bool(cred.password_encrypted),
        has_private_key=bool(cred.private_key_encrypted),
        snmp_version=cred.snmp_version,
        vendor_driver=cred.vendor_driver,
    )
