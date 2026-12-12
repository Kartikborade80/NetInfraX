import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import require_permission, resolve_organization_id
from app.db.session import get_db
from app.models.device import Device
from app.models.monitoring_config import (
    Alert,
    AlertRule,
    Incident,
    IncidentComment,
    MaintenanceWindow,
    NotificationItem,
)
from app.models.user import User
from app.schemas.monitoring_config import (
    AlertCreate,
    AlertOut,
    AlertRuleCreate,
    AlertRuleOut,
    IncidentCommentCreate,
    IncidentCommentOut,
    IncidentCreate,
    IncidentOut,
    IncidentUpdate,
    MaintenanceWindowCreate,
    MaintenanceWindowOut,
    NotificationOut,
)
from app.services.alert_engine import raise_alert_and_notify
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(tags=["Alerts, Notifications & Incidents"])


@router.get("/alerts/rules", response_model=list[AlertRuleOut])
def list_alert_rules(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(select(AlertRule).where(AlertRule.organization_id == org_id).order_by(AlertRule.name)).all()
    )


@router.post("/alerts/rules", response_model=AlertRuleOut, status_code=status.HTTP_201_CREATED)
def create_alert_rule(
    payload: AlertRuleCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rule = AlertRule(organization_id=org_id, **payload.model_dump())
    db.add(rule)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="alert_rule.created",
        resource_type="alert_rule",
        resource_id=rule.id,
        summary=f"Created alert rule '{rule.name}' ({rule.metric_name} {rule.operator} {rule.threshold})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/alerts/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert_rule(
    rule_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rule = db.scalar(select(AlertRule).where(AlertRule.id == rule_id, AlertRule.organization_id == org_id))
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert rule not found")
    db.delete(rule)
    db.commit()


@router.get("/alerts/maintenance", response_model=list[MaintenanceWindowOut])
def list_maintenance_windows(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(MaintenanceWindow)
            .where(MaintenanceWindow.organization_id == org_id)
            .order_by(MaintenanceWindow.starts_at.desc())
        ).all()
    )


@router.post("/alerts/maintenance", response_model=MaintenanceWindowOut, status_code=status.HTTP_201_CREATED)
def create_maintenance_window(
    payload: MaintenanceWindowCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    if payload.device_id:
        dev = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id))
        if not dev:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
        dev.status = "maintenance"

    win = MaintenanceWindow(
        organization_id=org_id,
        created_by_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(win)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="maintenance.scheduled",
        resource_type="maintenance_window",
        resource_id=win.id,
        summary=f"Scheduled maintenance window '{win.title}'",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(win)
    return win


@router.delete("/alerts/maintenance/{window_id}", status_code=status.HTTP_204_NO_CONTENT)
def end_maintenance_window(
    window_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    win = db.scalar(
        select(MaintenanceWindow).where(
            MaintenanceWindow.id == window_id, MaintenanceWindow.organization_id == org_id
        )
    )
    if not win:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance window not found")
    if win.device_id:
        dev = db.get(Device, win.device_id)
        if dev and dev.status == "maintenance":
            dev.status = "unknown"
    db.delete(win)
    db.commit()


@router.get("/alerts", response_model=list[AlertOut])
def list_alerts(
    status_filter: str | None = None,
    severity: str | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    stmt = select(Alert).where(Alert.organization_id == org_id)
    if status_filter:
        stmt = stmt.where(Alert.status == status_filter)
    if severity:
        stmt = stmt.where(Alert.severity == severity)
    alerts = list(db.scalars(stmt.order_by(Alert.created_at.desc()).limit(100)).all())
    dev_ids = {a.device_id for a in alerts if a.device_id}
    dev_names = (
        {d.id: d.name for d in db.scalars(select(Device).where(Device.id.in_(dev_ids))).all()}
        if dev_ids
        else {}
    )
    return [
        AlertOut(
            id=a.id,
            device_id=a.device_id,
            device_name=dev_names.get(a.device_id) if a.device_id else None,
            alert_type=a.alert_type,
            severity=a.severity,
            title=a.title,
            message=a.message,
            status=a.status,
            metric_value=a.metric_value,
            resolved_at=a.resolved_at,
            created_at=a.created_at,
        )
        for a in alerts
    ]


@router.post("/alerts", response_model=AlertOut, status_code=status.HTTP_201_CREATED)
def create_alert(
    payload: AlertCreate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    dev = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id)) if payload.device_id else None
    alert = raise_alert_and_notify(
        db,
        org_id=org_id,
        alert_type=payload.alert_type,
        severity=payload.severity,
        title=payload.title,
        message=payload.message,
        device=dev,
        metric_value=payload.metric_value,
    )
    db.commit()
    db.refresh(alert)
    return AlertOut(
        id=alert.id,
        device_id=alert.device_id,
        device_name=dev.name if dev else None,
        alert_type=alert.alert_type,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        status=alert.status,
        metric_value=alert.metric_value,
        resolved_at=alert.resolved_at,
        created_at=alert.created_at,
    )


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(
    alert_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    alert = db.scalar(select(Alert).where(Alert.id == alert_id, Alert.organization_id == org_id))
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    alert.status = "acknowledged"
    alert.acknowledged_by_id = current_user.id
    db.commit()
    db.refresh(alert)
    return AlertOut(
        id=alert.id,
        device_id=alert.device_id,
        alert_type=alert.alert_type,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        status=alert.status,
        metric_value=alert.metric_value,
        resolved_at=alert.resolved_at,
        created_at=alert.created_at,
    )


@router.post("/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(
    alert_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    alert = db.scalar(select(Alert).where(Alert.id == alert_id, Alert.organization_id == org_id))
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    alert.status = "resolved"
    alert.resolved_at = datetime.now(UTC)
    db.commit()
    db.refresh(alert)
    return AlertOut(
        id=alert.id,
        device_id=alert.device_id,
        alert_type=alert.alert_type,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        status=alert.status,
        metric_value=alert.metric_value,
        resolved_at=alert.resolved_at,
        created_at=alert.created_at,
    )


@router.post("/alerts/{alert_id}/create-incident", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def escalate_alert_to_incident(
    alert_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    alert = db.scalar(select(Alert).where(Alert.id == alert_id, Alert.organization_id == org_id))
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    inc = Incident(
        organization_id=org_id,
        ticket_number=f"INC-{uuid.uuid4().hex[:6].upper()}",
        alert_id=alert.id,
        device_id=alert.device_id,
        created_by_id=current_user.id,
        title=alert.title,
        description=alert.message,
        priority="critical" if alert.severity == "critical" else "high",
        status="open",
    )
    alert.status = "acknowledged"
    alert.acknowledged_by_id = current_user.id
    db.add(inc)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="incident.created_from_alert",
        resource_type="incident",
        resource_id=inc.id,
        summary=f"Created incident {inc.ticket_number} from alert '{alert.title}'",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return db.scalar(select(Incident).options(joinedload(Incident.comments)).where(Incident.id == inc.id))


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(NotificationItem)
            .where(
                NotificationItem.organization_id == org_id,
                NotificationItem.user_id == current_user.id,
            )
            .order_by(NotificationItem.created_at.desc())
            .limit(40)
        ).all()
    )


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    n = db.scalar(
        select(NotificationItem).where(
            NotificationItem.id == notification_id, NotificationItem.user_id == current_user.id
        )
    )
    if n:
        n.is_read = True
        db.commit()
    return {"status": "read"}


@router.get("/incidents", response_model=list[IncidentOut])
def list_incidents(
    status_filter: str | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    stmt = select(Incident).options(joinedload(Incident.comments)).where(Incident.organization_id == org_id)
    if status_filter:
        stmt = stmt.where(Incident.status == status_filter)
    rows = list(db.scalars(stmt.order_by(Incident.created_at.desc())).unique().all())
    dev_ids = {i.device_id for i in rows if i.device_id}
    dev_names = (
        {d.id: d.name for d in db.scalars(select(Device).where(Device.id.in_(dev_ids))).all()}
        if dev_ids
        else {}
    )
    return [
        IncidentOut(
            id=i.id,
            ticket_number=i.ticket_number,
            alert_id=i.alert_id,
            device_id=i.device_id,
            device_name=dev_names.get(i.device_id) if i.device_id else None,
            assigned_engineer_id=i.assigned_engineer_id,
            title=i.title,
            description=i.description,
            priority=i.priority,
            status=i.status,
            escalation_level=i.escalation_level,
            escalated_at=i.escalated_at,
            resolved_at=i.resolved_at,
            resolution_notes=i.resolution_notes,
            comments=[IncidentCommentOut.model_validate(c) for c in i.comments],
            created_at=i.created_at,
            updated_at=i.updated_at,
        )
        for i in rows
    ]


@router.post("/incidents", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    inc = Incident(
        organization_id=org_id,
        ticket_number=f"INC-{uuid.uuid4().hex[:6].upper()}",
        created_by_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(inc)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="incident.created",
        resource_type="incident",
        resource_id=inc.id,
        summary=f"Created incident {inc.ticket_number}: {inc.title}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    return db.scalar(select(Incident).options(joinedload(Incident.comments)).where(Incident.id == inc.id))


@router.patch("/incidents/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    inc = db.scalar(
        select(Incident)
        .options(joinedload(Incident.comments))
        .where(Incident.id == incident_id, Incident.organization_id == org_id)
    )
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(inc, field, value)
    if payload.status in ("resolved", "closed") and not inc.resolved_at:
        inc.resolved_at = datetime.now(UTC)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="incident.updated",
        resource_type="incident",
        resource_id=inc.id,
        summary=f"Updated incident {inc.ticket_number} (status={inc.status})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(inc)
    return inc


@router.post("/incidents/{incident_id}/comments", response_model=IncidentCommentOut, status_code=status.HTTP_201_CREATED)
def add_incident_comment(
    incident_id: uuid.UUID,
    payload: IncidentCommentCreate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    inc = db.scalar(select(Incident).where(Incident.id == incident_id, Incident.organization_id == org_id))
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    comment = IncidentComment(
        organization_id=org_id,
        incident_id=inc.id,
        author_id=current_user.id,
        author_email=current_user.email,
        comment_type=payload.comment_type,
        body=payload.body,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@router.post("/incidents/{incident_id}/escalate", response_model=IncidentOut)
def escalate_incident(
    incident_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("troubleshooting:run")),
    db: Session = Depends(get_db),
):
    inc = db.scalar(
        select(Incident)
        .options(joinedload(Incident.comments))
        .where(Incident.id == incident_id, Incident.organization_id == org_id)
    )
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    inc.escalation_level += 1
    inc.status = "escalated"
    inc.priority = "critical"
    inc.escalated_at = datetime.now(UTC)
    db.add(
        IncidentComment(
            organization_id=org_id,
            incident_id=inc.id,
            author_id=current_user.id,
            author_email=current_user.email,
            comment_type="escalation",
            body=f"Escalated to level {inc.escalation_level} by {current_user.email}",
        )
    )
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="incident.escalated",
        resource_type="incident",
        resource_id=inc.id,
        summary=f"Escalated incident {inc.ticket_number} to level {inc.escalation_level}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(inc)
    return inc
