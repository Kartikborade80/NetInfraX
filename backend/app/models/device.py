import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class CustomDeviceType(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "custom_device_types"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="custom", nullable=False)
    icon_key: Mapped[str] = mapped_column(String(64), default="cpu", nullable=False)
    color: Mapped[str] = mapped_column(String(32), default="#3b82f6", nullable=False)
    default_ports_count: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class Device(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "devices"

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
    assigned_engineer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    custom_device_type_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("custom_device_types.id", ondelete="SET NULL")
    )

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    hostname: Mapped[str | None] = mapped_column(String(160), index=True)
    device_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    manufacturer: Mapped[str | None] = mapped_column(String(120))
    model_number: Mapped[str | None] = mapped_column(String(120))
    serial_number: Mapped[str | None] = mapped_column(String(160))

    management_ip: Mapped[str | None] = mapped_column(String(64), index=True)
    mac_address: Mapped[str | None] = mapped_column(String(64), index=True)
    subnet_mask: Mapped[str | None] = mapped_column(String(64))
    default_gateway: Mapped[str | None] = mapped_column(String(64))
    dns_servers: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)

    firmware_version: Mapped[str | None] = mapped_column(String(120))
    os_name: Mapped[str | None] = mapped_column(String(120))
    location_description: Mapped[str | None] = mapped_column(String(255))
    rack_name: Mapped[str | None] = mapped_column(String(120))
    rack_unit: Mapped[int | None] = mapped_column(Integer)
    installation_date: Mapped[date | None] = mapped_column(Date)
    warranty_expiry: Mapped[date | None] = mapped_column(Date)
    warranty_provider: Mapped[str | None] = mapped_column(String(160))

    status: Mapped[str] = mapped_column(
        String(32), default="unknown", index=True, nullable=False
    )  # online | offline | warning | unknown | maintenance
    uptime_seconds: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    last_config_update: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    environment_mode: Mapped[str] = mapped_column(String(30), default="production", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)

    interfaces: Mapped[list["DeviceInterface"]] = relationship(
        back_populates="device", cascade="all, delete-orphan"
    )
    documents: Mapped[list["DeviceDocument"]] = relationship(
        back_populates="device", cascade="all, delete-orphan"
    )
    configs: Mapped[list["DeviceConfig"]] = relationship(
        back_populates="device", cascade="all, delete-orphan"
    )


class DeviceInterface(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "device_interfaces"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    port_number: Mapped[int] = mapped_column(Integer, nullable=False)
    port_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    mac_address: Mapped[str | None] = mapped_column(String(64))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    vlan_id: Mapped[int | None] = mapped_column(Integer)
    allowed_vlans: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default="access", nullable=False)
    speed_mbps: Mapped[int | None] = mapped_column(Integer)
    cable_type: Mapped[str | None] = mapped_column(String(40))
    cable_id: Mapped[str | None] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    rx_bps: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tx_bps: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    last_status_change: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    device: Mapped["Device"] = relationship(back_populates="interfaces")


class DeviceConnection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "device_connections"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    diagram_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("network_diagrams.id", ondelete="SET NULL"), index=True
    )
    source_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_interface_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("device_interfaces.id", ondelete="SET NULL")
    )
    target_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_interface_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("device_interfaces.id", ondelete="SET NULL")
    )
    connection_type: Mapped[str] = mapped_column(
        String(32), default="ethernet", nullable=False
    )  # ethernet | fiber | wireless
    cable_type: Mapped[str | None] = mapped_column(String(64))
    cable_id: Mapped[str | None] = mapped_column(String(80))
    speed_mbps: Mapped[int | None] = mapped_column(Integer)
    label: Mapped[str | None] = mapped_column(String(160))
    verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class DeviceDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "device_documents"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream", nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    device: Mapped["Device"] = relationship(back_populates="documents")


class DeviceConfig(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "device_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    config_type: Mapped[str] = mapped_column(String(32), nullable=False)  # running | startup
    encrypted_content: Mapped[str] = mapped_column(Text, nullable=False)
    checksum: Mapped[str] = mapped_column(String(128), nullable=False)
    version_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    device: Mapped["Device"] = relationship(back_populates="configs")
