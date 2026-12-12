import csv
import io
import ipaddress
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.rbac import require_permission, resolve_organization_id
from app.db.session import get_db
from app.models.device import Device
from app.models.infrastructure import DhcpRecord, IpAddress, IpAllocationHistory, Subnet
from app.models.user import User
from app.schemas.infrastructure import (
    DhcpRecordCreate,
    DhcpRecordOut,
    IpAddressCreate,
    IpAddressOut,
    IpAddressUpdate,
    IpAllocationHistoryOut,
    SubnetCreate,
    SubnetOut,
    SubnetUpdate,
)
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(prefix="/ipam", tags=["IP Address Management (IPAM)"])


def _usable_host_count(net: ipaddress.IPv4Network | ipaddress.IPv6Network) -> int:
    if net.version == 4:
        if net.prefixlen >= 31:
            return net.num_addresses
        return max(net.num_addresses - 2, 0)
    return min(net.num_addresses, 1_000_000)


def _serialize_subnet(subnet: Subnet, ips: list[IpAddress], dup_set: set[str]) -> SubnetOut:
    net = ipaddress.ip_network(subnet.cidr, strict=False)
    total_hosts = _usable_host_count(net)
    assigned = sum(1 for i in ips if i.status == "assigned")
    reserved = sum(1 for i in ips if i.status == "reserved")
    observed = sum(1 for i in ips if i.status == "observed")
    used = assigned + reserved + observed
    available = max(total_hosts - used, 0)
    util = round((used / total_hosts) * 100.0, 2) if total_hosts > 0 else 0.0
    dups = sum(1 for i in ips if i.ip_address in dup_set)

    return SubnetOut(
        id=subnet.id,
        organization_id=subnet.organization_id,
        branch_id=subnet.branch_id,
        department_id=subnet.department_id,
        name=subnet.name,
        cidr=subnet.cidr,
        ip_version=subnet.ip_version,
        gateway=subnet.gateway,
        dns_servers=subnet.dns_servers or [],
        vlan_number=subnet.vlan_number,
        is_dhcp_managed=subnet.is_dhcp_managed,
        description=subnet.description,
        total_hosts=total_hosts,
        assigned_count=assigned,
        reserved_count=reserved,
        observed_count=observed,
        available_count=available,
        utilization_percent=util,
        duplicate_count=dups,
        created_at=subnet.created_at,
    )


def _duplicate_ip_set(db: Session, org_id: uuid.UUID) -> set[str]:
    ips = list(
        db.scalars(
            select(IpAddress).where(
                IpAddress.organization_id == org_id,
                IpAddress.status.in_(["assigned", "reserved", "observed"]),
            )
        ).all()
    )
    counts: dict[str, int] = {}
    for row in ips:
        counts[row.ip_address] = counts.get(row.ip_address, 0) + 1
    return {ip for ip, count in counts.items() if count > 1}


@router.get("/subnets", response_model=list[SubnetOut])
def list_subnets(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    subnets = list(db.scalars(select(Subnet).where(Subnet.organization_id == org_id).order_by(Subnet.cidr)).all())
    all_ips = list(db.scalars(select(IpAddress).where(IpAddress.organization_id == org_id)).all())
    dup_set = _duplicate_ip_set(db, org_id)
    by_subnet: dict[uuid.UUID, list[IpAddress]] = {}
    for ip in all_ips:
        by_subnet.setdefault(ip.subnet_id, []).append(ip)
    return [_serialize_subnet(s, by_subnet.get(s.id, []), dup_set) for s in subnets]


@router.post("/subnets", response_model=SubnetOut, status_code=status.HTTP_201_CREATED)
def create_subnet(
    payload: SubnetCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    try:
        net = ipaddress.ip_network(payload.cidr.strip(), strict=False)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid CIDR: {exc}") from exc

    if payload.gateway:
        try:
            gw = ipaddress.ip_address(payload.gateway.strip())
            if gw not in net:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Gateway IP does not belong to the subnet CIDR",
                )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid gateway IP: {exc}") from exc

    subnet = Subnet(
        organization_id=org_id,
        name=payload.name.strip(),
        cidr=str(net),
        ip_version=net.version,
        gateway=payload.gateway.strip() if payload.gateway else None,
        dns_servers=payload.dns_servers,
        vlan_number=payload.vlan_number,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        is_dhcp_managed=payload.is_dhcp_managed,
        description=payload.description,
    )
    db.add(subnet)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="ipam.subnet_created",
        resource_type="subnet",
        resource_id=subnet.id,
        summary=f"Created IPv{subnet.ip_version} subnet {subnet.cidr} ({subnet.name})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(subnet)
    return _serialize_subnet(subnet, [], set())


@router.patch("/subnets/{subnet_id}", response_model=SubnetOut)
def update_subnet(
    subnet_id: uuid.UUID,
    payload: SubnetUpdate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    subnet = db.scalar(select(Subnet).where(Subnet.id == subnet_id, Subnet.organization_id == org_id))
    if not subnet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subnet not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(subnet, field, value)
    db.commit()
    db.refresh(subnet)
    ips = list(db.scalars(select(IpAddress).where(IpAddress.subnet_id == subnet.id)).all())
    return _serialize_subnet(subnet, ips, _duplicate_ip_set(db, org_id))


@router.delete("/subnets/{subnet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subnet(
    subnet_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    subnet = db.scalar(select(Subnet).where(Subnet.id == subnet_id, Subnet.organization_id == org_id))
    if not subnet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subnet not found")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="ipam.subnet_deleted",
        resource_type="subnet",
        resource_id=subnet.id,
        summary=f"Deleted subnet {subnet.cidr}",
        ip_address=extract_client_ip(request),
    )
    db.delete(subnet)
    db.commit()


@router.get("/subnets/{subnet_id}/available")
def list_available_ips(
    subnet_id: uuid.UUID,
    limit: int = 25,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    subnet = db.scalar(select(Subnet).where(Subnet.id == subnet_id, Subnet.organization_id == org_id))
    if not subnet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subnet not found")

    net = ipaddress.ip_network(subnet.cidr, strict=False)
    taken = set(
        db.scalars(
            select(IpAddress.ip_address).where(
                IpAddress.subnet_id == subnet.id,
                IpAddress.status != "available",
            )
        ).all()
    )
    if subnet.gateway:
        taken.add(subnet.gateway)

    available = []
    hosts_iter = net.hosts() if net.prefixlen < (31 if net.version == 4 else 127) else iter(net)
    for host in hosts_iter:
        addr = str(host)
        if addr not in taken:
            available.append(addr)
            if len(available) >= min(limit, 100):
                break
    return {"subnet_id": str(subnet.id), "cidr": subnet.cidr, "available_ips": available}


@router.get("/ips", response_model=list[IpAddressOut])
def list_ip_addresses(
    subnet_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    search: str | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    stmt = select(IpAddress).where(IpAddress.organization_id == org_id)
    if subnet_id:
        stmt = stmt.where(IpAddress.subnet_id == subnet_id)
    if status_filter:
        stmt = stmt.where(IpAddress.status == status_filter)
    if search:
        p = f"%{search}%"
        stmt = stmt.where(
            or_(
                IpAddress.ip_address.ilike(p),
                IpAddress.hostname.ilike(p),
                IpAddress.mac_address.ilike(p),
                IpAddress.description.ilike(p),
            )
        )
    rows = list(db.scalars(stmt.order_by(IpAddress.ip_address)).all())
    dup_set = _duplicate_ip_set(db, org_id)
    dev_ids = {r.device_id for r in rows if r.device_id}
    dev_names = (
        {d.id: d.name for d in db.scalars(select(Device).where(Device.id.in_(dev_ids))).all()}
        if dev_ids
        else {}
    )
    return [
        IpAddressOut(
            id=r.id,
            subnet_id=r.subnet_id,
            device_id=r.device_id,
            interface_id=r.interface_id,
            ip_address=r.ip_address,
            ip_version=r.ip_version,
            status=r.status,
            mac_address=r.mac_address,
            hostname=r.hostname,
            description=r.description,
            device_name=dev_names.get(r.device_id) if r.device_id else None,
            is_duplicate=r.ip_address in dup_set,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.post("/ips", response_model=IpAddressOut, status_code=status.HTTP_201_CREATED)
def allocate_ip_address(
    payload: IpAddressCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    subnet = db.scalar(select(Subnet).where(Subnet.id == payload.subnet_id, Subnet.organization_id == org_id))
    if not subnet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subnet not found")

    try:
        addr = ipaddress.ip_address(payload.ip_address.strip())
        net = ipaddress.ip_network(subnet.cidr, strict=False)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid IP address: {exc}") from exc

    if addr not in net:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"IP {addr} is outside subnet {subnet.cidr}",
        )

    device_name = None
    if payload.device_id:
        dev = db.scalar(select(Device).where(Device.id == payload.device_id, Device.organization_id == org_id))
        if not dev:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
        device_name = dev.name

    row = IpAddress(
        organization_id=org_id,
        subnet_id=subnet.id,
        device_id=payload.device_id,
        interface_id=payload.interface_id,
        ip_address=str(addr),
        ip_version=addr.version,
        status=payload.status,
        mac_address=payload.mac_address,
        hostname=payload.hostname,
        description=payload.description,
    )
    db.add(row)
    db.flush()

    db.add(
        IpAllocationHistory(
            organization_id=org_id,
            ip_address_id=row.id,
            ip_address=row.ip_address,
            action="allocated",
            previous_status=None,
            new_status=row.status,
            device_name=device_name,
            actor_email=current_user.email,
            notes=payload.description,
        )
    )
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="ipam.ip_allocated",
        resource_type="ip_address",
        resource_id=row.id,
        summary=f"Recorded IP {row.ip_address} as {row.status}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(row)
    dup_set = _duplicate_ip_set(db, org_id)
    return IpAddressOut(
        id=row.id,
        subnet_id=row.subnet_id,
        device_id=row.device_id,
        interface_id=row.interface_id,
        ip_address=row.ip_address,
        ip_version=row.ip_version,
        status=row.status,
        mac_address=row.mac_address,
        hostname=row.hostname,
        description=row.description,
        device_name=device_name,
        is_duplicate=row.ip_address in dup_set,
        updated_at=row.updated_at,
    )


@router.patch("/ips/{ip_id}", response_model=IpAddressOut)
def update_ip_address(
    ip_id: uuid.UUID,
    payload: IpAddressUpdate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    row = db.scalar(select(IpAddress).where(IpAddress.id == ip_id, IpAddress.organization_id == org_id))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="IP record not found")

    prev_status = row.status
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)

    dev_name = None
    if row.device_id:
        dev = db.get(Device, row.device_id)
        dev_name = dev.name if dev else None

    db.add(
        IpAllocationHistory(
            organization_id=org_id,
            ip_address_id=row.id,
            ip_address=row.ip_address,
            action="updated",
            previous_status=prev_status,
            new_status=row.status,
            device_name=dev_name,
            actor_email=current_user.email,
            notes=row.description,
        )
    )
    db.commit()
    db.refresh(row)
    dup_set = _duplicate_ip_set(db, org_id)
    return IpAddressOut(
        id=row.id,
        subnet_id=row.subnet_id,
        device_id=row.device_id,
        interface_id=row.interface_id,
        ip_address=row.ip_address,
        ip_version=row.ip_version,
        status=row.status,
        mac_address=row.mac_address,
        hostname=row.hostname,
        description=row.description,
        device_name=dev_name,
        is_duplicate=row.ip_address in dup_set,
        updated_at=row.updated_at,
    )


@router.delete("/ips/{ip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ip_address(
    ip_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    row = db.scalar(select(IpAddress).where(IpAddress.id == ip_id, IpAddress.organization_id == org_id))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="IP record not found")
    db.add(
        IpAllocationHistory(
            organization_id=org_id,
            ip_address_id=None,
            ip_address=row.ip_address,
            action="released",
            previous_status=row.status,
            new_status="available",
            actor_email=current_user.email,
        )
    )
    db.delete(row)
    db.commit()


@router.get("/duplicates")
def detect_duplicate_ips(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    dup_set = _duplicate_ip_set(db, org_id)
    rows = list(
        db.scalars(
            select(IpAddress).where(
                IpAddress.organization_id == org_id,
                IpAddress.ip_address.in_(dup_set) if dup_set else False,
            )
        ).all()
    )
    devices = list(
        db.scalars(
            select(Device).where(Device.organization_id == org_id, Device.management_ip.is_not(None))
        ).all()
    )
    dev_ip_counts: dict[str, list[str]] = {}
    for d in devices:
        dev_ip_counts.setdefault(d.management_ip, []).append(d.name)
    device_conflicts = [
        {"ip_address": ip, "devices": names}
        for ip, names in dev_ip_counts.items()
        if len(names) > 1
    ]

    return {
        "duplicate_ipam_ips": sorted(dup_set),
        "ipam_conflict_records": len(rows),
        "device_management_ip_conflicts": device_conflicts,
    }


@router.get("/history", response_model=list[IpAllocationHistoryOut])
def list_ip_history(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(IpAllocationHistory)
            .where(IpAllocationHistory.organization_id == org_id)
            .order_by(IpAllocationHistory.created_at.desc())
            .limit(150)
        ).all()
    )


@router.get("/export")
def export_ipam_csv(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    subnets = {s.id: s for s in db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all()}
    devices = {d.id: d for d in db.scalars(select(Device).where(Device.organization_id == org_id)).all()}
    ips = list(
        db.scalars(
            select(IpAddress).where(IpAddress.organization_id == org_id).order_by(IpAddress.ip_address)
        ).all()
    )
    dup_set = _duplicate_ip_set(db, org_id)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["IP Address", "Version", "Subnet", "Status", "Hostname", "MAC Address", "Device", "Duplicate", "Description"])
    for row in ips:
        subnet = subnets.get(row.subnet_id)
        dev = devices.get(row.device_id) if row.device_id else None
        writer.writerow([
            row.ip_address,
            f"IPv{row.ip_version}",
            subnet.cidr if subnet else "",
            row.status,
            row.hostname or "",
            row.mac_address or "",
            dev.name if dev else "",
            "YES" if row.ip_address in dup_set else "NO",
            row.description or "",
        ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="netinfrax-ipam-report.csv"'},
    )


@router.get("/dhcp", response_model=list[DhcpRecordOut])
def list_dhcp_records(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(select(DhcpRecord).where(DhcpRecord.organization_id == org_id).order_by(DhcpRecord.scope_name)).all()
    )


@router.post("/dhcp", response_model=DhcpRecordOut, status_code=status.HTTP_201_CREATED)
def create_dhcp_record(
    payload: DhcpRecordCreate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    subnet = db.scalar(select(Subnet).where(Subnet.id == payload.subnet_id, Subnet.organization_id == org_id))
    if not subnet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subnet not found")
    rec = DhcpRecord(organization_id=org_id, **payload.model_dump())
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.delete("/dhcp/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dhcp_record(
    record_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    rec = db.scalar(select(DhcpRecord).where(DhcpRecord.id == record_id, DhcpRecord.organization_id == org_id))
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DHCP scope not found")
    db.delete(rec)
    db.commit()
