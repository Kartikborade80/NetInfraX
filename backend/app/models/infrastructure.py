import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class NetworkRack(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "network_racks"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("buildings.id", ondelete="SET NULL"), index=True
    )
    floor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("floors.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    total_units: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    location_detail: Mapped[str | None] = mapped_column(String(255))
    power_capacity_watts: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list["RackItem"]] = relationship(
        back_populates="rack", cascade="all, delete-orphan", order_by="RackItem.u_start.desc()"
    )


class RackItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "rack_items"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rack_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("network_racks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL"), index=True
    )
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    item_type: Mapped[str] = mapped_column(String(64), default="switch", nullable=False)
    u_start: Mapped[int] = mapped_column(Integer, nullable=False)
    u_height: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    mounting_side: Mapped[str] = mapped_column(String(20), default="front", nullable=False)  # front | rear | full
    power_draw_watts: Mapped[int | None] = mapped_column(Integer)
    color: Mapped[str] = mapped_column(String(32), default="#3b82f6", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    rack: Mapped["NetworkRack"] = relationship(back_populates="items")


class NetworkAsset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "network_assets"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL"), index=True
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("buildings.id", ondelete="SET NULL"), index=True
    )
    floor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("floors.id", ondelete="SET NULL"), index=True
    )
    assigned_department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )

    asset_tag: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    qr_token: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    device_name: Mapped[str] = mapped_column(String(160), nullable=False)
    device_type: Mapped[str] = mapped_column(String(64), nullable=False)
    manufacturer: Mapped[str | None] = mapped_column(String(120))
    model_number: Mapped[str | None] = mapped_column(String(120))
    serial_number: Mapped[str | None] = mapped_column(String(160), index=True)

    purchase_date: Mapped[date | None] = mapped_column(Date)
    purchase_cost: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    supplier_name: Mapped[str | None] = mapped_column(String(160))
    supplier_contact: Mapped[str | None] = mapped_column(String(200))
    warranty_expiry_date: Mapped[date | None] = mapped_column(Date)
    installation_location: Mapped[str | None] = mapped_column(String(255))
    lifecycle_status: Mapped[str] = mapped_column(
        String(40), default="deployed", nullable=False
    )  # ordered | in_stock | deployed | maintenance | retired | disposed
    documents_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    history_records: Mapped[list["AssetHistoryRecord"]] = relationship(
        back_populates="asset", cascade="all, delete-orphan", order_by="AssetHistoryRecord.event_date.desc()"
    )


class AssetHistoryRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "asset_history_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    asset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("network_assets.id", ondelete="CASCADE"), index=True, nullable=False
    )
    record_type: Mapped[str] = mapped_column(String(32), nullable=False)  # maintenance | replacement
    event_date: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    performed_by: Mapped[str | None] = mapped_column(String(160))
    cost: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    asset: Mapped["NetworkAsset"] = relationship(back_populates="history_records")


class Subnet(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "subnets"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    cidr: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    ip_version: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    gateway: Mapped[str | None] = mapped_column(String(64))
    dns_servers: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    vlan_number: Mapped[int | None] = mapped_column(Integer)
    is_dhcp_managed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class IpAddress(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ip_addresses"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subnet_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subnets.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL"), index=True
    )
    interface_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("device_interfaces.id", ondelete="SET NULL"), index=True
    )
    ip_address: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    ip_version: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="assigned", index=True, nullable=False
    )  # reserved | assigned | available | observed
    mac_address: Mapped[str | None] = mapped_column(String(64))
    hostname: Mapped[str | None] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)


class IpAllocationHistory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ip_allocation_history"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ip_address_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ip_addresses.id", ondelete="SET NULL"), index=True
    )
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(32))
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    device_name: Mapped[str | None] = mapped_column(String(160))
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )


class DhcpRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "dhcp_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subnet_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subnets.id", ondelete="CASCADE"), index=True, nullable=False
    )
    scope_name: Mapped[str] = mapped_column(String(120), nullable=False)
    range_start: Mapped[str] = mapped_column(String(64), nullable=False)
    range_end: Mapped[str] = mapped_column(String(64), nullable=False)
    lease_duration_seconds: Mapped[int] = mapped_column(Integer, default=86400, nullable=False)
    gateway: Mapped[str | None] = mapped_column(String(64))
    dns_servers: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    server_device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class Vlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "vlans"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    subnet_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subnets.id", ondelete="SET NULL"), index=True
    )
    vlan_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active | planned | deprecated
    gateway_ip: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(Text)
    allowed_trunk_devices: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)


class VlanChangeProposal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "vlan_change_proposals"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    vlan_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("vlans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    change_summary: Mapped[str] = mapped_column(String(255), nullable=False)
    proposed_commands: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )  # pending | approved | applied | rejected
