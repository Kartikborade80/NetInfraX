import difflib
import hashlib
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rbac import require_permission, resolve_organization_id
from app.core.security import decrypt_secret, encrypt_secret
from app.db.session import get_db
from app.models.device import Device, DeviceConfig
from app.models.monitoring_config import BackupSchedule, ConfigBackup, ConfigChangeRequest
from app.models.user import User
from app.schemas.monitoring_config import (
    BackupScheduleCreate,
    BackupScheduleOut,
    ConfigBackupCreate,
    ConfigBackupOut,
    ConfigChangeDecision,
    ConfigChangeRequestCreate,
    ConfigChangeRequestOut,
)
from app.services.alert_engine import raise_alert_and_notify
from app.services.audit import extract_client_ip, record_audit_log
from app.services.storage import read_bytes, upload_bytes

router = APIRouter(tags=["Configuration Backups & Change Management"])


def _read_backup_plaintext(backup: ConfigBackup) -> str:
    raw = read_bytes(backup.storage_key)
    if raw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Encrypted backup object unavailable")
    return decrypt_secret(raw.decode("utf-8"))


@router.get("/backups/schedules", response_model=list[BackupScheduleOut])
def list_backup_schedules(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("configs:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(BackupSchedule)
            .where(BackupSchedule.organization_id == org_id)
            .order_by(BackupSchedule.name)
        ).all()
    )


@router.post("/backups/schedules", response_model=BackupScheduleOut, status_code=status.HTTP_201_CREATED)
def create_backup_schedule(
    payload: BackupScheduleCreate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("configs:propose")),
    db: Session = Depends(get_db),
):
    sched = BackupSchedule(organization_id=org_id, **payload.model_dump())
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return sched


@router.delete("/backups/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_backup_schedule(
    schedule_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("configs:propose")),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(BackupSchedule).where(BackupSchedule.id == schedule_id, BackupSchedule.organization_id == org_id)
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup schedule not found")
    db.delete(row)
    db.commit()


@router.get("/backups", response_model=list[ConfigBackupOut])
def list_config_backups(
    device_id: uuid.UUID | None = None,
    config_type: str | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("configs:read")),
    db: Session = Depends(get_db),
):
    stmt = select(ConfigBackup).where(ConfigBackup.organization_id == org_id)
    if device_id:
        stmt = stmt.where(ConfigBackup.device_id == device_id)
    if config_type:
        stmt = stmt.where(ConfigBackup.config_type == config_type)
    rows = list(db.scalars(stmt.order_by(ConfigBackup.created_at.desc()).limit(100)).all())
    dev_ids = {r.device_id for r in rows}
    dev_names = (
        {d.id: d.name for d in db.scalars(select(Device).where(Device.id.in_(dev_ids))).all()}
        if dev_ids
        else {}
    )
    return [
        ConfigBackupOut(
            id=b.id,
            device_id=b.device_id,
            device_name=dev_names.get(b.device_id),
            config_type=b.config_type,
            version_number=b.version_number,
            backup_method=b.backup_method,
            status=b.status,
            checksum_sha256=b.checksum_sha256,
            size_bytes=b.size_bytes,
            has_changes_from_previous=b.has_changes_from_previous,
            notes=b.notes,
            created_at=b.created_at,
        )
        for b in rows
    ]


@router.post("/backups", response_model=ConfigBackupOut, status_code=status.HTTP_201_CREATED)
def create_config_backup(
    payload: ConfigBackupCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:propose")),
    db: Session = Depends(get_db),
):
    device = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id))
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    prev = db.scalar(
        select(ConfigBackup)
        .where(
            ConfigBackup.device_id == device.id,
            ConfigBackup.organization_id == org_id,
            ConfigBackup.config_type == payload.config_type,
            ConfigBackup.status == "success",
        )
        .order_by(ConfigBackup.version_number.desc())
    )
    max_ver = db.scalar(
        select(func.max(ConfigBackup.version_number)).where(
            ConfigBackup.device_id == device.id, ConfigBackup.config_type == payload.config_type
        )
    ) or 0
    next_ver = max_ver + 1

    checksum = hashlib.sha256(payload.content.encode("utf-8")).hexdigest()
    changed = bool(prev and prev.checksum_sha256 != checksum)

    encrypted = encrypt_secret(payload.content).encode("utf-8")
    settings = get_settings()
    key = f"{org_id}/backups/{device.id}/{payload.config_type}_v{next_ver}_{uuid.uuid4().hex[:8]}.enc"
    storage_key = upload_bytes(settings.S3_BUCKET_BACKUPS, key, encrypted, "application/octet-stream")

    backup = ConfigBackup(
        organization_id=org_id,
        device_id=device.id,
        created_by_id=current_user.id,
        config_type=payload.config_type,
        version_number=next_ver,
        backup_method=payload.backup_method,
        status="success",
        checksum_sha256=checksum,
        size_bytes=len(payload.content.encode("utf-8")),
        storage_key=storage_key,
        has_changes_from_previous=changed,
        notes=payload.notes,
    )
    db.add(backup)

    if changed and payload.backup_method == "scheduled":
        raise_alert_and_notify(
            db,
            org_id=org_id,
            alert_type="unexpected_config_change",
            severity="warning",
            title=f"Configuration drift detected on {device.name}",
            message=f"Scheduled {payload.config_type} backup v{next_ver} differs from previous snapshot.",
            device=device,
        )

    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="backup.created",
        resource_type="device",
        resource_id=device.id,
        summary=f"Created encrypted {payload.config_type} backup v{next_ver} for {device.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(backup)
    return ConfigBackupOut(
        id=backup.id,
        device_id=backup.device_id,
        device_name=device.name,
        config_type=backup.config_type,
        version_number=backup.version_number,
        backup_method=backup.backup_method,
        status=backup.status,
        checksum_sha256=backup.checksum_sha256,
        size_bytes=backup.size_bytes,
        has_changes_from_previous=backup.has_changes_from_previous,
        notes=backup.notes,
        created_at=backup.created_at,
    )


@router.get("/backups/compare")
def compare_backups(
    left_id: uuid.UUID,
    right_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("configs:read")),
    db: Session = Depends(get_db),
):
    left = db.scalar(select(ConfigBackup).where(ConfigBackup.id == left_id, ConfigBackup.organization_id == org_id))
    right = db.scalar(select(ConfigBackup).where(ConfigBackup.id == right_id, ConfigBackup.organization_id == org_id))
    if not left or not right:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup snapshot not found")

    left_text = _read_backup_plaintext(left)
    right_text = _read_backup_plaintext(right)
    diff_lines = list(
        difflib.unified_diff(
            left_text.splitlines(),
            right_text.splitlines(),
            fromfile=f"{left.config_type}-v{left.version_number}",
            tofile=f"{right.config_type}-v{right.version_number}",
            lineterm="",
        )
    )
    return {
        "left_version": left.version_number,
        "right_version": right.version_number,
        "has_differences": left.checksum_sha256 != right.checksum_sha256,
        "diff": "\n".join(diff_lines) or "No differences between selected configuration backups.",
    }


@router.get("/backups/{backup_id}/download")
def download_backup(
    backup_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:read")),
    db: Session = Depends(get_db),
):
    backup = db.scalar(
        select(ConfigBackup).where(ConfigBackup.id == backup_id, ConfigBackup.organization_id == org_id)
    )
    if not backup:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup not found")
    plaintext = _read_backup_plaintext(backup)
    dev = db.get(Device, backup.device_id)
    fname = f"{(dev.hostname or dev.name) if dev else 'device'}-{backup.config_type}-v{backup.version_number}.cfg"
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="backup.downloaded",
        resource_type="device",
        resource_id=backup.device_id,
        summary=f"Downloaded {backup.config_type} backup v{backup.version_number}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return Response(
        content=plaintext,
        media_type="text/plain",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/changes", response_model=list[ConfigChangeRequestOut])
def list_change_requests(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("configs:read")),
    db: Session = Depends(get_db),
):
    rows = list(
        db.scalars(
            select(ConfigChangeRequest)
            .where(ConfigChangeRequest.organization_id == org_id)
            .order_by(ConfigChangeRequest.created_at.desc())
        ).all()
    )
    dev_ids = {r.device_id for r in rows}
    dev_names = (
        {d.id: d.name for d in db.scalars(select(Device).where(Device.id.in_(dev_ids))).all()}
        if dev_ids
        else {}
    )
    return [
        ConfigChangeRequestOut(
            id=r.id,
            device_id=r.device_id,
            device_name=dev_names.get(r.device_id),
            target_backup_id=r.target_backup_id,
            request_type=r.request_type,
            config_type=r.config_type,
            title=r.title,
            change_reason=r.change_reason,
            diff_preview=r.diff_preview,
            status=r.status,
            approval_comment=r.approval_comment,
            applied_at=r.applied_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/changes", response_model=ConfigChangeRequestOut, status_code=status.HTTP_201_CREATED)
def submit_change_request(
    payload: ConfigChangeRequestCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:propose")),
    db: Session = Depends(get_db),
):
    device = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id))
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    if payload.request_type == "restore":
        if not payload.target_backup_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="target_backup_id is required for restore")
        target_backup = db.scalar(
            select(ConfigBackup).where(
                ConfigBackup.id == payload.target_backup_id,
                ConfigBackup.device_id == device.id,
                ConfigBackup.organization_id == org_id,
            )
        )
        if not target_backup:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target backup not found")
        proposed_text = _read_backup_plaintext(target_backup)
    else:
        if not payload.proposed_content:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="proposed_content is required")
        proposed_text = payload.proposed_content

    latest_cfg = db.scalar(
        select(DeviceConfig)
        .where(
            DeviceConfig.device_id == device.id,
            DeviceConfig.organization_id == org_id,
            DeviceConfig.config_type == payload.config_type,
        )
        .order_by(DeviceConfig.created_at.desc())
    )
    prev_text = decrypt_secret(latest_cfg.encrypted_content) if latest_cfg else ""
    diff_lines = list(
        difflib.unified_diff(
            prev_text.splitlines(),
            proposed_text.splitlines(),
            fromfile="current",
            tofile="proposed",
            lineterm="",
        )
    )

    req_obj = ConfigChangeRequest(
        organization_id=org_id,
        device_id=device.id,
        requested_by_id=current_user.id,
        target_backup_id=payload.target_backup_id,
        request_type=payload.request_type,
        config_type=payload.config_type,
        title=payload.title,
        change_reason=payload.change_reason,
        previous_encrypted_content=encrypt_secret(prev_text) if prev_text else "",
        proposed_encrypted_content=encrypt_secret(proposed_text),
        diff_preview="\n".join(diff_lines) or "Initial configuration assignment",
        status="pending_approval",
    )
    db.add(req_obj)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="change_request.submitted",
        resource_type="device",
        resource_id=device.id,
        summary=f"Submitted {payload.request_type} change request '{req_obj.title}' for {device.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(req_obj)
    return ConfigChangeRequestOut(
        id=req_obj.id,
        device_id=req_obj.device_id,
        device_name=device.name,
        target_backup_id=req_obj.target_backup_id,
        request_type=req_obj.request_type,
        config_type=req_obj.config_type,
        title=req_obj.title,
        change_reason=req_obj.change_reason,
        diff_preview=req_obj.diff_preview,
        status=req_obj.status,
        approval_comment=req_obj.approval_comment,
        applied_at=req_obj.applied_at,
        created_at=req_obj.created_at,
    )


@router.post("/changes/{change_id}/decide", response_model=ConfigChangeRequestOut)
def decide_change_request(
    change_id: uuid.UUID,
    payload: ConfigChangeDecision,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:approve")),
    db: Session = Depends(get_db),
):
    req_obj = db.scalar(
        select(ConfigChangeRequest).where(
            ConfigChangeRequest.id == change_id, ConfigChangeRequest.organization_id == org_id
        )
    )
    if not req_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Change request not found")
    if req_obj.status != "pending_approval":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Change request already decided")

    req_obj.status = payload.decision
    req_obj.approved_by_id = current_user.id
    req_obj.approval_comment = payload.comment

    dev = db.get(Device, req_obj.device_id)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action=f"change_request.{payload.decision}",
        resource_type="device",
        resource_id=req_obj.device_id,
        summary=f"{payload.decision.capitalize()} change request '{req_obj.title}' on {dev.name if dev else req_obj.device_id}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(req_obj)
    return ConfigChangeRequestOut(
        id=req_obj.id,
        device_id=req_obj.device_id,
        device_name=dev.name if dev else None,
        target_backup_id=req_obj.target_backup_id,
        request_type=req_obj.request_type,
        config_type=req_obj.config_type,
        title=req_obj.title,
        change_reason=req_obj.change_reason,
        diff_preview=req_obj.diff_preview,
        status=req_obj.status,
        approval_comment=req_obj.approval_comment,
        applied_at=req_obj.applied_at,
        created_at=req_obj.created_at,
    )


@router.post("/changes/{change_id}/apply", response_model=ConfigChangeRequestOut)
def apply_approved_change_request(
    change_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("configs:propose")),
    db: Session = Depends(get_db),
):
    req_obj = db.scalar(
        select(ConfigChangeRequest).where(
            ConfigChangeRequest.id == change_id, ConfigChangeRequest.organization_id == org_id
        )
    )
    if not req_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Change request not found")
    if req_obj.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Organization Admin approved change requests can be applied to devices",
        )

    device = db.get(Device, req_obj.device_id)
    proposed_plaintext = decrypt_secret(req_obj.proposed_encrypted_content)
    checksum = hashlib.sha256(proposed_plaintext.encode("utf-8")).hexdigest()

    # Persist applied config snapshot on device
    db.add(
        DeviceConfig(
            organization_id=org_id,
            device_id=req_obj.device_id,
            config_type=req_obj.config_type,
            encrypted_content=req_obj.proposed_encrypted_content,
            checksum=checksum,
            version_tag=f"chg-{str(req_obj.id)[:8]}",
            created_by_id=current_user.id,
        )
    )
    if device:
        device.last_config_update = datetime.now(UTC)

    req_obj.status = "applied"
    req_obj.applied_at = datetime.now(UTC)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="change_request.applied",
        resource_type="device",
        resource_id=req_obj.device_id,
        summary=f"Applied approved {req_obj.request_type} '{req_obj.title}' to {device.name if device else req_obj.device_id}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(req_obj)
    return ConfigChangeRequestOut(
        id=req_obj.id,
        device_id=req_obj.device_id,
        device_name=device.name if device else None,
        target_backup_id=req_obj.target_backup_id,
        request_type=req_obj.request_type,
        config_type=req_obj.config_type,
        title=req_obj.title,
        change_reason=req_obj.change_reason,
        diff_preview=req_obj.diff_preview,
        status=req_obj.status,
        approval_comment=req_obj.approval_comment,
        applied_at=req_obj.applied_at,
        created_at=req_obj.created_at,
    )
