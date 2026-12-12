import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DEVICE_TYPES = (
    "router",
    "switch",
    "l2_switch",
    "l3_switch",
    "firewall",
    "server",
    "computer",
    "laptop",
    "wireless_ap",
    "wireless_controller",
    "cctv_camera",
    "network_printer",
    "load_balancer",
    "modem",
    "ont",
    "cloud",
    "isp",
    "nas_storage",
    "rack",
    "iot_device",
    "custom",
)


class CustomDeviceTypeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: str = "custom"
    icon_key: str = "cpu"
    color: str = "#3b82f6"
    default_ports_count: int = Field(default=4, ge=1, le=96)
    description: str | None = None


class CustomDeviceTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    slug: str
    category: str
    icon_key: str
    color: str
    default_ports_count: int
    description: str | None = None


class DeviceInterfaceCreate(BaseModel):
    port_number: int = Field(ge=0, le=512)
    port_name: str = Field(min_length=1, max_length=120)
    status: Literal["up", "down", "admin_down", "warning", "unknown"] = "unknown"
    mac_address: str | None = None
    ip_address: str | None = None
    vlan_id: int | None = Field(default=None, ge=1, le=4094)
    allowed_vlans: list[int] = Field(default_factory=list)
    mode: Literal["access", "trunk", "routed"] = "access"
    speed_mbps: int | None = Field(default=1000, ge=1)
    cable_type: str | None = "ethernet"
    cable_id: str | None = None
    description: str | None = None


class DeviceInterfaceUpdate(BaseModel):
    port_number: int | None = Field(default=None, ge=0, le=512)
    port_name: str | None = None
    status: Literal["up", "down", "admin_down", "warning", "unknown"] | None = None
    mac_address: str | None = None
    ip_address: str | None = None
    vlan_id: int | None = Field(default=None, ge=1, le=4094)
    allowed_vlans: list[int] | None = None
    mode: Literal["access", "trunk", "routed"] | None = None
    speed_mbps: int | None = Field(default=None, ge=1)
    cable_type: str | None = None
    cable_id: str | None = None
    description: str | None = None


class DeviceInterfaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID
    port_number: int
    port_name: str
    status: str
    mac_address: str | None = None
    ip_address: str | None = None
    vlan_id: int | None = None
    allowed_vlans: list[int] = Field(default_factory=list)
    mode: str
    speed_mbps: int | None = None
    cable_type: str | None = None
    cable_id: str | None = None
    description: str | None = None
    rx_bps: int
    tx_bps: int
    last_status_change: datetime | None = None


class DeviceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    hostname: str | None = None
    device_type: str
    custom_device_type_id: uuid.UUID | None = None
    manufacturer: str | None = None
    model_number: str | None = None
    serial_number: str | None = None
    management_ip: str | None = None
    mac_address: str | None = None
    subnet_mask: str | None = None
    default_gateway: str | None = None
    dns_servers: list[str] = Field(default_factory=list)
    firmware_version: str | None = None
    os_name: str | None = None
    location_description: str | None = None
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    assigned_engineer_id: uuid.UUID | None = None
    rack_name: str | None = None
    rack_unit: int | None = None
    installation_date: date | None = None
    warranty_expiry: date | None = None
    warranty_provider: str | None = None
    status: Literal["online", "offline", "warning", "unknown", "maintenance"] = "unknown"
    notes: str | None = None
    initial_port_count: int = Field(default=0, ge=0, le=96)


class DeviceUpdate(BaseModel):
    name: str | None = None
    hostname: str | None = None
    device_type: str | None = None
    manufacturer: str | None = None
    model_number: str | None = None
    serial_number: str | None = None
    management_ip: str | None = None
    mac_address: str | None = None
    subnet_mask: str | None = None
    default_gateway: str | None = None
    dns_servers: list[str] | None = None
    firmware_version: str | None = None
    os_name: str | None = None
    location_description: str | None = None
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    assigned_engineer_id: uuid.UUID | None = None
    rack_name: str | None = None
    rack_unit: int | None = None
    installation_date: date | None = None
    warranty_expiry: date | None = None
    warranty_provider: str | None = None
    status: Literal["online", "offline", "warning", "unknown", "maintenance"] | None = None
    notes: str | None = None


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    assigned_engineer_id: uuid.UUID | None = None
    custom_device_type_id: uuid.UUID | None = None
    name: str
    hostname: str | None = None
    device_type: str
    manufacturer: str | None = None
    model_number: str | None = None
    serial_number: str | None = None
    management_ip: str | None = None
    mac_address: str | None = None
    subnet_mask: str | None = None
    default_gateway: str | None = None
    dns_servers: list[str] = Field(default_factory=list)
    firmware_version: str | None = None
    os_name: str | None = None
    location_description: str | None = None
    rack_name: str | None = None
    rack_unit: int | None = None
    installation_date: date | None = None
    warranty_expiry: date | None = None
    warranty_provider: str | None = None
    status: str
    uptime_seconds: int
    last_config_update: datetime | None = None
    environment_mode: str
    is_demo: bool
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class DeviceConnectionCreate(BaseModel):
    diagram_id: uuid.UUID | None = None
    source_device_id: uuid.UUID
    source_interface_id: uuid.UUID | None = None
    target_device_id: uuid.UUID
    target_interface_id: uuid.UUID | None = None
    connection_type: Literal["ethernet", "fiber", "wireless"] = "ethernet"
    cable_type: str | None = "Cat6A"
    cable_id: str | None = None
    speed_mbps: int | None = 1000
    label: str | None = None
    verified: bool = True


class DeviceConnectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    diagram_id: uuid.UUID | None = None
    source_device_id: uuid.UUID
    source_interface_id: uuid.UUID | None = None
    target_device_id: uuid.UUID
    target_interface_id: uuid.UUID | None = None
    connection_type: str
    cable_type: str | None = None
    cable_id: str | None = None
    speed_mbps: int | None = None
    label: str | None = None
    verified: bool
    created_at: datetime
    source_device_name: str | None = None
    source_port_name: str | None = None
    target_device_name: str | None = None
    target_port_name: str | None = None
    path_display: str | None = None


class DeviceDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID
    title: str
    file_name: str
    content_type: str
    size_bytes: int
    notes: str | None = None
    created_at: datetime


class DeviceConfigCreate(BaseModel):
    config_type: Literal["running", "startup"] = "running"
    content: str = Field(min_length=1)
    version_tag: str = Field(default="manual-snapshot", max_length=64)


class DeviceConfigOut(BaseModel):
    id: uuid.UUID
    device_id: uuid.UUID
    config_type: str
    checksum: str
    version_tag: str
    content: str
    created_at: datetime
