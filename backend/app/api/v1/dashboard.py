import ipaddress
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.rbac import require_permission, require_roles, resolve_organization_id
from app.db.session import get_db
from app.models.device import Device, DeviceConnection
from app.models.diagram import NetworkDiagram
from app.models.infrastructure import IpAddress, Subnet, Vlan
from app.models.monitoring_config import Alert, Incident
from app.models.operations import NetworkCollector
from app.models.organization import Branch, Building, Department, Floor, Organization
from app.models.user import AuditLog, User
from app.schemas.auth import OrganizationOut
from app.schemas.users import AuditLogOut, DashboardSummaryOut

router = APIRouter(tags=["Dashboard & Platform Overview"])


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, org_id)

    devices = list(db.scalars(select(Device).where(Device.organization_id == org_id)).all())
    total_devices = len(devices)
    total_routers = sum(1 for d in devices if d.device_type == "router")
    total_switches = sum(1 for d in devices if d.device_type in ("switch", "l2_switch", "l3_switch"))
    total_firewalls = sum(1 for d in devices if d.device_type == "firewall")
    total_servers = sum(1 for d in devices if d.device_type == "server")

    online_devices = sum(1 for d in devices if d.status == "online")
    offline_devices = sum(1 for d in devices if d.status == "offline")
    warning_devices = sum(1 for d in devices if d.status == "warning")
    unknown_devices = sum(1 for d in devices if d.status == "unknown")
    maintenance_devices = sum(1 for d in devices if d.status == "maintenance")

    monitored_total = online_devices + offline_devices + warning_devices
    availability = round((online_devices + warning_devices) / monitored_total * 100.0, 2) if monitored_total > 0 else 0.0

    total_branches = db.scalar(select(func.count(Branch.id)).where(Branch.organization_id == org_id)) or 0
    total_buildings = db.scalar(select(func.count(Building.id)).where(Building.organization_id == org_id)) or 0
    total_floors = db.scalar(select(func.count(Floor.id)).where(Floor.organization_id == org_id)) or 0
    total_departments = db.scalar(select(func.count(Department.id)).where(Department.organization_id == org_id)) or 0
    total_diagrams = db.scalar(select(func.count(NetworkDiagram.id)).where(NetworkDiagram.organization_id == org_id)) or 0
    total_connections = db.scalar(select(func.count(DeviceConnection.id)).where(DeviceConnection.organization_id == org_id)) or 0
    total_vlans = db.scalar(select(func.count(Vlan.id)).where(Vlan.organization_id == org_id)) or 0
    active_collectors = db.scalar(
        select(func.count(NetworkCollector.id)).where(
            NetworkCollector.organization_id == org_id,
            NetworkCollector.status == "online",
        )
    ) or 0
    active_incidents = db.scalar(
        select(func.count(Incident.id)).where(
            Incident.organization_id == org_id,
            Incident.status.in_(["open", "investigating", "escalated"]),
        )
    ) or 0
    critical_alerts = db.scalar(
        select(func.count(Alert.id)).where(
            Alert.organization_id == org_id,
            Alert.severity == "critical",
            Alert.status == "open",
        )
    ) or 0

    subnets = list(db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all())
    total_ip_cap = 0
    for s in subnets:
        net = ipaddress.ip_network(s.cidr, strict=False)
        if net.version == 4:
            total_ip_cap += net.num_addresses if net.prefixlen >= 31 else max(net.num_addresses - 2, 0)
        else:
            total_ip_cap += min(net.num_addresses, 1_000_000)
    used_ips = db.scalar(
        select(func.count(IpAddress.id)).where(
            IpAddress.organization_id == org_id,
            IpAddress.status.in_(["assigned", "reserved", "observed"]),
        )
    ) or 0
    ip_util = round((used_ips / total_ip_cap) * 100.0, 2) if total_ip_cap > 0 else 0.0

    recent_logs = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.organization_id == org_id)
            .order_by(AuditLog.created_at.desc())
            .limit(10)
        ).all()
    )

    return DashboardSummaryOut(
        organization_name=org.name if org else "Organization",
        environment_mode=org.environment_mode if org else "production",
        is_demo=org.is_demo if org else False,
        total_devices=total_devices,
        total_routers=total_routers,
        total_switches=total_switches,
        total_firewalls=total_firewalls,
        total_servers=total_servers,
        online_devices=online_devices,
        offline_devices=offline_devices,
        warning_devices=warning_devices,
        unknown_devices=unknown_devices,
        maintenance_devices=maintenance_devices,
        active_collectors=active_collectors,
        total_branches=total_branches,
        total_buildings=total_buildings,
        total_floors=total_floors,
        total_departments=total_departments,
        total_diagrams=total_diagrams,
        total_connections=total_connections,
        total_vlans=total_vlans,
        ip_utilization_percent=ip_util,
        active_incidents=active_incidents,
        critical_alerts=critical_alerts,
        network_availability_percent=availability,
        recent_audit_logs=[AuditLogOut.model_validate(item) for item in recent_logs],
    )


@router.get("/super-admin/overview")
def get_super_admin_overview(
    _: User = Depends(require_roles(["super_admin"])),
    db: Session = Depends(get_db),
):
    orgs = list(db.scalars(select(Organization).order_by(Organization.created_at.desc())).all())
    total_users = db.scalar(select(func.count(User.id))) or 0
    total_devices = db.scalar(select(func.count(Device.id))) or 0
    total_diagrams = db.scalar(select(func.count(NetworkDiagram.id))) or 0
    recent_logs = list(
        db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(25)).all()
    )
    return {
        "total_organizations": len(orgs),
        "total_users": total_users,
        "total_devices": total_devices,
        "total_diagrams": total_diagrams,
        "organizations": [OrganizationOut.model_validate(o) for o in orgs],
        "recent_audit_logs": [AuditLogOut.model_validate(a) for a in recent_logs],
    }
