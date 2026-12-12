import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.device import Device
from app.models.monitoring_config import (
    Alert,
    AlertRule,
    Incident,
    MaintenanceWindow,
    MetricSnapshot,
    NotificationItem,
)
from app.models.user import User


def is_device_in_maintenance(
    db: Session,
    org_id: uuid.UUID,
    device_id: uuid.UUID | None,
    device_status: str | None = None,
) -> bool:
    if device_status == "maintenance":
        return True
    now = datetime.now(UTC)
    windows = list(
        db.scalars(
            select(MaintenanceWindow).where(
                MaintenanceWindow.organization_id == org_id,
                MaintenanceWindow.is_active.is_(True),
                or_(
                    MaintenanceWindow.device_id.is_(None),
                    MaintenanceWindow.device_id == device_id,
                ),
            )
        ).all()
    )
    for w in windows:
        start = w.starts_at if w.starts_at.tzinfo else w.starts_at.replace(tzinfo=UTC)
        end = w.ends_at if w.ends_at.tzinfo else w.ends_at.replace(tzinfo=UTC)
        if start <= now <= end:
            return True
    return False


def _next_ticket_number(db: Session) -> str:
    return f"INC-{uuid.uuid4().hex[:6].upper()}"


def raise_alert_and_notify(
    db: Session,
    *,
    org_id: uuid.UUID,
    alert_type: str,
    severity: str,
    title: str,
    message: str,
    device: Device | None = None,
    collector_id: uuid.UUID | None = None,
    rule: AlertRule | None = None,
    metric_value: float | None = None,
    auto_incident: bool = False,
) -> Alert:
    suppressed = is_device_in_maintenance(
        db, org_id, device.id if device else None, device.status if device else None
    )
    alert = Alert(
        organization_id=org_id,
        device_id=device.id if device else None,
        collector_id=collector_id,
        rule_id=rule.id if rule else None,
        alert_type=alert_type,
        severity=severity,
        title=title,
        message=message,
        status="suppressed" if suppressed else "open",
        metric_value=metric_value,
    )
    db.add(alert)
    db.flush()

    if not suppressed:
        recipients = list(
            db.scalars(select(User).where(User.organization_id == org_id, User.is_active.is_(True))).all()
        )
        for usr in recipients[:10]:
            db.add(
                NotificationItem(
                    organization_id=org_id,
                    user_id=usr.id,
                    channel="in_app",
                    severity=severity,
                    title=title,
                    body=message,
                )
            )
        if auto_incident:
            db.add(
                Incident(
                    organization_id=org_id,
                    ticket_number=_next_ticket_number(db),
                    alert_id=alert.id,
                    device_id=device.id if device else None,
                    title=title,
                    description=message,
                    priority="critical" if severity == "critical" else "high",
                    status="open",
                )
            )
    return alert


def _compare_metric(value: float, operator: str, threshold: float) -> bool:
    if operator == "gt":
        return value > threshold
    if operator == "gte":
        return value >= threshold
    if operator == "lt":
        return value < threshold
    if operator == "eq":
        return value == threshold
    return False


def evaluate_metric_sample(
    db: Session,
    *,
    org_id: uuid.UUID,
    device: Device,
    sample: MetricSnapshot,
    collector_id: uuid.UUID | None = None,
) -> list[Alert]:
    created_alerts: list[Alert] = []

    if sample.status == "offline":
        if device.device_type == "router":
            atype = "router_offline"
        elif device.device_type in ("switch", "l2_switch", "l3_switch"):
            atype = "switch_offline"
        else:
            atype = "server_unavailable"
        created_alerts.append(
            raise_alert_and_notify(
                db,
                org_id=org_id,
                alert_type=atype,
                severity="critical",
                title=f"{device.name} is offline",
                message=f"Device {device.name} ({device.management_ip or 'no IP'}) reported offline.",
                device=device,
                collector_id=collector_id,
            )
        )

    rules = list(
        db.scalars(
            select(AlertRule).where(AlertRule.organization_id == org_id, AlertRule.is_enabled.is_(True))
        ).all()
    )
    metric_values = {
        "cpu_percent": sample.cpu_percent,
        "memory_percent": sample.memory_percent,
        "latency_ms": sample.latency_ms,
        "packet_loss_percent": sample.packet_loss_percent,
        "bandwidth_mbps": round((sample.bandwidth_in_bps + sample.bandwidth_out_bps) / 1_000_000, 2),
    }

    for rule in rules:
        val = metric_values.get(rule.metric_name)
        if val is None:
            continue
        if _compare_metric(float(val), rule.operator, rule.threshold):
            created_alerts.append(
                raise_alert_and_notify(
                    db,
                    org_id=org_id,
                    alert_type=rule.alert_type,
                    severity=rule.severity,
                    title=f"{rule.name}: {device.name}",
                    message=f"{rule.metric_name}={val} breached threshold ({rule.operator} {rule.threshold}).",
                    device=device,
                    collector_id=collector_id,
                    rule=rule,
                    metric_value=float(val),
                    auto_incident=rule.auto_create_incident,
                )
            )
    return created_alerts
