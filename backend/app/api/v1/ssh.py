import re
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import require_permission, resolve_organization_id, user_has_permission
from app.core.security import decode_token
from app.db.session import SessionLocal, get_db
from app.models.device import Device
from app.models.operations import DeviceCredential, NetworkCollector, SshActivityLog, SshSession
from app.models.organization import Organization
from app.models.user import User
from app.schemas.operations import SshCommandRequest, SshSessionCreate, SshSessionOut
from app.services.audit import extract_client_ip, record_audit_log
from app.services.vendors import resolve_vendor_adapter

router = APIRouter(prefix="/ssh", tags=["Secure Browser SSH Terminal"])

CRITICAL_COMMAND_PATTERNS = (
    r"\bconf(igure)?\s+t(erminal)?\b",
    r"\breload\b",
    r"\bwrite\s+erase\b",
    r"\berase\b",
    r"\bdelete\b",
    r"\bno\s+router\b",
    r"\bshutdown\b",
    r"\breset-configuration\b",
    r"\bfactory-reset\b",
    r"\bformat\b",
)

WRITE_COMMAND_PREFIXES = ("conf", "set ", "delete ", "no ", "interface ", "vlan ", "ip ", "write", "copy", "reload")


def _is_critical_command(cmd: str) -> bool:
    low = cmd.strip().lower()
    return any(re.search(pattern, low) for pattern in CRITICAL_COMMAND_PATTERNS)


def _is_write_command(cmd: str) -> bool:
    low = cmd.strip().lower()
    return any(low.startswith(prefix) for prefix in WRITE_COMMAND_PREFIXES) or _is_critical_command(low)


def _evaluate_and_log_command(
    db: Session,
    session_obj: SshSession,
    actor: User,
    command: str,
    approval_confirmed: bool,
) -> dict:
    now = datetime.now(UTC)
    exp = session_obj.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    if session_obj.status != "active" or exp <= now:
        session_obj.status = "timed_out" if exp <= now else session_obj.status
        db.commit()
        raise HTTPException(status_code=status.HTTP_408_REQUEST_TIMEOUT, detail="SSH session expired or closed")

    cmd = command.strip()
    if session_obj.is_read_only and _is_write_command(cmd):
        log = SshActivityLog(
            organization_id=session_obj.organization_id,
            session_id=session_obj.id,
            actor_email=actor.email,
            command=cmd,
            was_blocked=True,
            requires_approval=False,
            output_preview="Blocked: read-only SSH session does not permit configuration commands.",
        )
        db.add(log)
        db.commit()
        return {"blocked": True, "requires_approval": False, "output": log.output_preview}

    if _is_critical_command(cmd):
        can_approve = user_has_permission(actor, "configs:approve")
        if not (can_approve and approval_confirmed):
            log = SshActivityLog(
                organization_id=session_obj.organization_id,
                session_id=session_obj.id,
                actor_email=actor.email,
                command=cmd,
                was_blocked=True,
                requires_approval=True,
                output_preview="Approval required: critical configuration command intercepted before execution.",
            )
            db.add(log)
            db.commit()
            return {"blocked": True, "requires_approval": True, "output": log.output_preview}

    device = db.get(Device, session_obj.device_id)
    org = db.get(Organization, session_obj.organization_id)
    adapter = resolve_vendor_adapter(device.manufacturer if device else None)

    if org and org.environment_mode == "lab":
        output = _simulate_lab_cli(device, adapter, cmd)
    else:
        cred = db.scalar(select(DeviceCredential).where(DeviceCredential.device_id == session_obj.device_id))
        if not cred:
            output = "No encrypted device credentials configured in Vault; command logged but not dispatched."
        else:
            output = (
                f"[Queued for Local Collector Relay -> {device.management_ip}:{cred.ssh_port}] "
                f"Command '{cmd}' validated with encrypted Vault credentials."
            )

    log = SshActivityLog(
        organization_id=session_obj.organization_id,
        session_id=session_obj.id,
        actor_email=actor.email,
        command=cmd,
        was_blocked=False,
        requires_approval=False,
        output_preview=output,
    )
    db.add(log)
    db.commit()
    return {"blocked": False, "requires_approval": False, "output": output}


def _simulate_lab_cli(device: Device | None, adapter: dict | None, cmd: str) -> str:
    low = cmd.lower()
    host = (device.hostname or device.name) if device else "lab-device"
    if low in ("show version", "get system status", "/system resource print", "display version"):
        return (
            f"[ISOLATED LAB] {host} ({device.manufacturer if device else 'Generic'} "
            f"{device.model_number or ''})\nOS: {device.os_name or 'Network OS'} "
            f"Version: {device.firmware_version or '17.9-lab'}\nUptime: {device.uptime_seconds if device else 0}s"
        )
    if "interface" in low or "port" in low:
        return f"[ISOLATED LAB] {host} interface status: management={device.management_ip if device else 'N/A'} (up/up)"
    if "run" in low or "config" in low:
        return f"[ISOLATED LAB] hostname {host}\n! Driver: {adapter['netmiko_driver'] if adapter else 'generic'}"
    return f"[ISOLATED LAB] Executed '{cmd}' on {host}"


@router.get("/sessions", response_model=list[SshSessionOut])
def list_ssh_sessions(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(SshSession)
            .options(joinedload(SshSession.activity_logs))
            .where(SshSession.organization_id == org_id)
            .order_by(SshSession.created_at.desc())
            .limit(30)
        )
        .unique()
        .all()
    )


@router.post("/sessions", response_model=SshSessionOut, status_code=status.HTTP_201_CREATED)
def create_ssh_session(
    payload: SshSessionCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    device = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id))
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    if payload.collector_id:
        col = db.scalar(
            select(NetworkCollector).where(
                NetworkCollector.id == payload.collector_id,
                NetworkCollector.organization_id == org_id,
            )
        )
        if not col:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collector not found")

    # Enforce read-only unless user has configs:propose or configs:approve
    can_write_cfg = user_has_permission(current_user, "configs:propose") or user_has_permission(
        current_user, "configs:approve"
    )
    read_only = True if not can_write_cfg else bool(payload.read_only)

    now = datetime.now(UTC)
    sess = SshSession(
        organization_id=org_id,
        device_id=device.id,
        collector_id=payload.collector_id,
        user_id=current_user.id,
        user_email=current_user.email,
        is_read_only=read_only,
        status="active",
        timeout_minutes=payload.timeout_minutes,
        expires_at=now + timedelta(minutes=payload.timeout_minutes),
    )
    db.add(sess)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="ssh.session_started",
        resource_type="device",
        resource_id=device.id,
        summary=f"Opened SSH session on {device.name} (read_only={read_only})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return db.scalar(
        select(SshSession).options(joinedload(SshSession.activity_logs)).where(SshSession.id == sess.id)
    )


@router.post("/sessions/{session_id}/command")
def execute_ssh_command(
    session_id: uuid.UUID,
    payload: SshCommandRequest,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    sess = db.scalar(
        select(SshSession).where(SshSession.id == session_id, SshSession.organization_id == org_id)
    )
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SSH session not found")
    return _evaluate_and_log_command(db, sess, current_user, payload.command, payload.approval_confirmed)


@router.post("/sessions/{session_id}/close", response_model=SshSessionOut)
def close_ssh_session(
    session_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    sess = db.scalar(
        select(SshSession)
        .options(joinedload(SshSession.activity_logs))
        .where(SshSession.id == session_id, SshSession.organization_id == org_id)
    )
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SSH session not found")
    sess.status = "closed"
    sess.closed_at = datetime.now(UTC)
    db.commit()
    db.refresh(sess)
    return sess


@router.websocket("/ws/{session_id}")
async def ssh_terminal_websocket(websocket: WebSocket, session_id: uuid.UUID, token: str):
    try:
        claims = decode_token(token, expected_type="access")
        user_id = uuid.UUID(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        await websocket.close(code=4401)
        return

    with SessionLocal() as db:
        user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
        sess = db.scalar(select(SshSession).where(SshSession.id == session_id))
        if not user or not sess or sess.organization_id != user.organization_id:
            await websocket.close(code=4403)
            return

    await websocket.accept()
    await websocket.send_json({"type": "banner", "output": f"Connected to NetInfraX Secure SSH Relay (read_only={sess.is_read_only})"})
    try:
        while True:
            data = await websocket.receive_json()
            cmd = data.get("command", "")
            approval_confirmed = bool(data.get("approval_confirmed", False))
            with SessionLocal() as db:
                actor = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
                live_sess = db.scalar(select(SshSession).where(SshSession.id == session_id))
                if not actor or not live_sess:
                    await websocket.close(code=4403)
                    return
                try:
                    result = _evaluate_and_log_command(db, live_sess, actor, cmd, approval_confirmed)
                    await websocket.send_json({"type": "result", **result})
                except HTTPException as exc:
                    await websocket.send_json({"type": "error", "output": exc.detail})
                    await websocket.close(code=4408)
                    return
    except WebSocketDisconnect:
        return
