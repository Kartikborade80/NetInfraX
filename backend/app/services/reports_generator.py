import csv
import io
import uuid

from openpyxl import Workbook
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.device import Device, DeviceConnection, DeviceInterface
from app.models.infrastructure import IpAddress, NetworkAsset, Subnet, Vlan
from app.models.monitoring_config import Alert, ConfigBackup, ConfigChangeRequest, Incident
from app.models.organization import Branch, Organization
from app.models.user import AuditLog, User

REPORT_TYPES = [
    {"key": "complete_infrastructure", "label": "Complete Network Infrastructure Report"},
    {"key": "network_topology", "label": "Network Topology Report"},
    {"key": "device_inventory", "label": "Network Device Inventory Report"},
    {"key": "ip_allocation", "label": "IP Address Allocation Report"},
    {"key": "vlan_configuration", "label": "VLAN Configuration Report"},
    {"key": "port_utilization", "label": "Port Utilization Report"},
    {"key": "network_availability", "label": "Network Availability Report"},
    {"key": "network_downtime", "label": "Network Downtime Report"},
    {"key": "config_changes", "label": "Configuration Change Report"},
    {"key": "config_backups", "label": "Configuration Backup Report"},
    {"key": "network_security", "label": "Network Security Report"},
    {"key": "incident_management", "label": "Incident Management Report"},
    {"key": "network_assets", "label": "Network Asset Report"},
    {"key": "engineer_handover", "label": "Network Engineer Handover Report"},
]


def build_report_dataset(db: Session, org_id: uuid.UUID, report_type: str) -> dict:
    org = db.get(Organization, org_id)
    org_name = org.name if org else "Organization"
    devices = list(db.scalars(select(Device).where(Device.organization_id == org_id).order_by(Device.name)).all())
    dev_map = {d.id: d for d in devices}

    if report_type == "device_inventory":
        headers = ["Name", "Hostname", "Type", "Manufacturer", "Model", "Management IP", "Status"]
        rows = [[d.name, d.hostname or "", d.device_type, d.manufacturer or "", d.model_number or "", d.management_ip or "", d.status] for d in devices]
    elif report_type == "network_topology":
        conns = list(db.scalars(select(DeviceConnection).where(DeviceConnection.organization_id == org_id)).all())
        headers = ["Source Device", "Target Device", "Medium", "Cable Type", "Speed (Mbps)", "Verified"]
        rows = [
            [
                dev_map[c.source_device_id].name if c.source_device_id in dev_map else str(c.source_device_id),
                dev_map[c.target_device_id].name if c.target_device_id in dev_map else str(c.target_device_id),
                c.connection_type,
                c.cable_type or "",
                c.speed_mbps or "",
                "Yes" if c.verified else "No",
            ]
            for c in conns
        ]
    elif report_type == "ip_allocation":
        ips = list(db.scalars(select(IpAddress).where(IpAddress.organization_id == org_id)).all())
        subnets = {s.id: s for s in db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all()}
        headers = ["IP Address", "Version", "Subnet", "Status", "Hostname", "Device"]
        rows = [
            [
                i.ip_address,
                f"IPv{i.ip_version}",
                subnets[i.subnet_id].cidr if i.subnet_id in subnets else "",
                i.status,
                i.hostname or "",
                dev_map[i.device_id].name if i.device_id in dev_map else "",
            ]
            for i in ips
        ]
    elif report_type == "vlan_configuration":
        vlans = list(db.scalars(select(Vlan).where(Vlan.organization_id == org_id).order_by(Vlan.vlan_id)).all())
        headers = ["VLAN ID", "Name", "Status", "Gateway IP", "Description"]
        rows = [[v.vlan_id, v.name, v.status, v.gateway_ip or "", v.description or ""] for v in vlans]
    elif report_type == "port_utilization":
        ports = list(db.scalars(select(DeviceInterface).where(DeviceInterface.organization_id == org_id)).all())
        headers = ["Device", "Port", "Status", "Mode", "VLAN", "Speed (Mbps)", "Cable ID"]
        rows = [
            [
                dev_map[p.device_id].name if p.device_id in dev_map else "",
                p.port_name,
                p.status,
                p.mode,
                p.vlan_id or "",
                p.speed_mbps or "",
                p.cable_id or "",
            ]
            for p in ports
        ]
    elif report_type in ("network_availability", "network_downtime"):
        headers = ["Device", "Type", "Management IP", "Status", "Uptime (s)"]
        filtered = [d for d in devices if d.status == "offline"] if report_type == "network_downtime" else devices
        rows = [[d.name, d.device_type, d.management_ip or "", d.status, d.uptime_seconds] for d in filtered]
    elif report_type == "config_changes":
        changes = list(db.scalars(select(ConfigChangeRequest).where(ConfigChangeRequest.organization_id == org_id)).all())
        headers = ["Device", "Title", "Type", "Config", "Status", "Created"]
        rows = [
            [
                dev_map[c.device_id].name if c.device_id in dev_map else "",
                c.title,
                c.request_type,
                c.config_type,
                c.status,
                c.created_at.isoformat(),
            ]
            for c in changes
        ]
    elif report_type == "config_backups":
        backups = list(db.scalars(select(ConfigBackup).where(ConfigBackup.organization_id == org_id)).all())
        headers = ["Device", "Type", "Version", "Method", "Status", "Changed", "Created"]
        rows = [
            [
                dev_map[b.device_id].name if b.device_id in dev_map else "",
                b.config_type,
                b.version_number,
                b.backup_method,
                b.status,
                "Yes" if b.has_changes_from_previous else "No",
                b.created_at.isoformat(),
            ]
            for b in backups
        ]
    elif report_type == "network_security":
        users = list(db.scalars(select(User).where(User.organization_id == org_id)).all())
        alerts = list(db.scalars(select(Alert).where(Alert.organization_id == org_id, Alert.status == "open")).all())
        mfa_count = sum(1 for u in users if u.mfa_enabled)
        headers = ["Security Control", "Observed Value", "Notes"]
        rows = [
            ["User MFA Adoption", f"{mfa_count}/{len(users)}", "Accounts with TOTP MFA enabled"],
            ["Open Security/Network Alerts", str(len(alerts)), "Unresolved alerts requiring review"],
            ["Tracked Devices", str(len(devices)), "Devices under RBAC & audit control"],
        ]
    elif report_type == "incident_management":
        incidents = list(db.scalars(select(Incident).where(Incident.organization_id == org_id)).all())
        headers = ["Ticket", "Title", "Priority", "Status", "Escalation Level", "Created"]
        rows = [[i.ticket_number, i.title, i.priority, i.status, i.escalation_level, i.created_at.isoformat()] for i in incidents]
    elif report_type == "network_assets":
        assets = list(db.scalars(select(NetworkAsset).where(NetworkAsset.organization_id == org_id)).all())
        headers = ["Asset Tag", "Device Name", "Serial", "Warranty Expiry", "Lifecycle", "QR Token"]
        rows = [[a.asset_tag, a.device_name, a.serial_number or "", str(a.warranty_expiry_date or ""), a.lifecycle_status, a.qr_token] for a in assets]
    else:
        # complete_infrastructure or engineer_handover
        branches = list(db.scalars(select(Branch).where(Branch.organization_id == org_id)).all())
        vlans = list(db.scalars(select(Vlan).where(Vlan.organization_id == org_id)).all())
        subnets = list(db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all())
        logs = list(db.scalars(select(AuditLog).where(AuditLog.organization_id == org_id).order_by(AuditLog.created_at.desc()).limit(10)).all())
        headers = ["Section", "Metric / Entity", "Details"]
        rows = [
            ["Organization", org_name, f"Mode: {org.environment_mode if org else 'production'}"],
            ["Branches", str(len(branches)), ", ".join(b.name for b in branches) or "None"],
            ["Devices", str(len(devices)), ", ".join(f"{d.name} ({d.management_ip or 'no IP'})" for d in devices[:10])],
            ["VLANs", str(len(vlans)), ", ".join(f"{v.vlan_id}:{v.name}" for v in vlans[:10])],
            ["Subnets", str(len(subnets)), ", ".join(s.cidr for s in subnets[:10])],
            ["Recent Audit Events", str(len(logs)), "; ".join(log.summary for log in logs[:5])],
        ]

    label = next((r["label"] for r in REPORT_TYPES if r["key"] == report_type), report_type)
    return {"title": f"{org_name} — {label}", "headers": headers, "rows": rows}


def render_report_bytes(dataset: dict, export_format: str) -> tuple[bytes, str]:
    fmt = export_format.lower()
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(dataset["headers"])
        for row in dataset["rows"]:
            writer.writerow(row)
        return buf.getvalue().encode("utf-8"), "text/csv"

    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "NetInfraX Report"
        ws.append([dataset["title"]])
        ws.append([])
        ws.append(dataset["headers"])
        for row in dataset["rows"]:
            ws.append([str(cell) if cell is not None else "" for cell in row])
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    # PDF via ReportLab
    out = io.BytesIO()
    pdf = canvas.Canvas(out, pagesize=letter)
    width, height = letter
    y = height - 48
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(40, y, dataset["title"][:90])
    y -= 24
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(40, y, " | ".join(str(h) for h in dataset["headers"])[:110])
    y -= 16
    pdf.setFont("Helvetica", 8)
    for row in dataset["rows"]:
        if y < 50:
            pdf.showPage()
            y = height - 48
            pdf.setFont("Helvetica", 8)
        line = " | ".join(str(c) for c in row)[:115]
        pdf.drawString(40, y, line)
        y -= 13
    pdf.save()
    return out.getvalue(), "application/pdf"
