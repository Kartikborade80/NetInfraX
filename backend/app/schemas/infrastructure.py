import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RackItemCreate(BaseModel):
    device_id: uuid.UUID | None = None
    label: str = Field(min_length=1, max_length=160)
    item_type: str = Field(default="switch", max_length=64)
    u_start: int = Field(ge=1, le=60)
    u_height: int = Field(default=1, ge=1, le=48)
    mounting_side: Literal["front", "rear", "full"] = "front"
    power_draw_watts: int | None = Field(default=None, ge=0)
    color: str = "#3b82f6"
    notes: str | None = None


class RackItemUpdate(BaseModel):
    device_id: uuid.UUID | None = None
    label: str | None = None
    item_type: str | None = None
    u_start: int | None = Field(default=None, ge=1, le=60)
    u_height: int | None = Field(default=None, ge=1, le=48)
    mounting_side: Literal["front", "rear", "full"] | None = None
    power_draw_watts: int | None = Field(default=None, ge=0)
    color: str | None = None
    notes: str | None = None


class RackItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rack_id: uuid.UUID
    device_id: uuid.UUID | None = None
    label: str
    item_type: str
    u_start: int
    u_height: int
    mounting_side: str
    power_draw_watts: int | None = None
    color: str
    notes: str | None = None


class RackCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=40)
    total_units: int = Field(default=42, ge=4, le=60)
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    location_detail: str | None = None
    power_capacity_watts: int | None = Field(default=None, ge=0)
    notes: str | None = None


class RackUpdate(BaseModel):
    name: str | None = None
    code: str | None = None
    total_units: int | None = Field(default=None, ge=4, le=60)
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    location_detail: str | None = None
    power_capacity_watts: int | None = Field(default=None, ge=0)
    notes: str | None = None


class RackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    name: str
    code: str
    total_units: int
    location_detail: str | None = None
    power_capacity_watts: int | None = None
    notes: str | None = None
    items: list[RackItemOut] = Field(default_factory=list)
    used_units: int = 0
    available_units: int = 0
    utilization_percent: float = 0.0
    total_power_draw_watts: int = 0
    created_at: datetime


class AssetHistoryCreate(BaseModel):
    record_type: Literal["maintenance", "replacement"] = "maintenance"
    event_date: date | None = None
    summary: str = Field(min_length=2, max_length=255)
    performed_by: str | None = None
    cost: float | None = Field(default=None, ge=0)
    notes: str | None = None


class AssetHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    asset_id: uuid.UUID
    record_type: str
    event_date: date
    summary: str
    performed_by: str | None = None
    cost: float | None = None
    notes: str | None = None
    created_at: datetime


class AssetCreate(BaseModel):
    asset_tag: str = Field(min_length=1, max_length=80)
    device_id: uuid.UUID | None = None
    device_name: str = Field(min_length=1, max_length=160)
    device_type: str = Field(min_length=1, max_length=64)
    manufacturer: str | None = None
    model_number: str | None = None
    serial_number: str | None = None
    purchase_date: date | None = None
    purchase_cost: float | None = Field(default=None, ge=0)
    currency: str = "USD"
    supplier_name: str | None = None
    supplier_contact: str | None = None
    warranty_expiry_date: date | None = None
    installation_location: str | None = None
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    assigned_department_id: uuid.UUID | None = None
    lifecycle_status: Literal["ordered", "in_stock", "deployed", "maintenance", "retired", "disposed"] = "deployed"
    notes: str | None = None


class AssetUpdate(BaseModel):
    asset_tag: str | None = None
    device_id: uuid.UUID | None = None
    device_name: str | None = None
    device_type: str | None = None
    manufacturer: str | None = None
    model_number: str | None = None
    serial_number: str | None = None
    purchase_date: date | None = None
    purchase_cost: float | None = Field(default=None, ge=0)
    currency: str | None = None
    supplier_name: str | None = None
    supplier_contact: str | None = None
    warranty_expiry_date: date | None = None
    installation_location: str | None = None
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    assigned_department_id: uuid.UUID | None = None
    lifecycle_status: Literal["ordered", "in_stock", "deployed", "maintenance", "retired", "disposed"] | None = None
    notes: str | None = None


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    device_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    assigned_department_id: uuid.UUID | None = None
    asset_tag: str
    qr_token: str
    qr_url_path: str = ""
    device_name: str
    device_type: str
    manufacturer: str | None = None
    model_number: str | None = None
    serial_number: str | None = None
    purchase_date: date | None = None
    purchase_cost: float | None = None
    currency: str
    supplier_name: str | None = None
    supplier_contact: str | None = None
    warranty_expiry_date: date | None = None
    installation_location: str | None = None
    lifecycle_status: str
    documents_json: list = Field(default_factory=list)
    notes: str | None = None
    history_records: list[AssetHistoryOut] = Field(default_factory=list)
    created_at: datetime


class SubnetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    cidr: str = Field(min_length=3, max_length=64)
    gateway: str | None = None
    dns_servers: list[str] = Field(default_factory=list)
    vlan_number: int | None = Field(default=None, ge=1, le=4094)
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    is_dhcp_managed: bool = False
    description: str | None = None


class SubnetUpdate(BaseModel):
    name: str | None = None
    gateway: str | None = None
    dns_servers: list[str] | None = None
    vlan_number: int | None = Field(default=None, ge=1, le=4094)
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    is_dhcp_managed: bool | None = None
    description: str | None = None


class SubnetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    name: str
    cidr: str
    ip_version: int
    gateway: str | None = None
    dns_servers: list[str] = Field(default_factory=list)
    vlan_number: int | None = None
    is_dhcp_managed: bool
    description: str | None = None
    total_hosts: int = 0
    assigned_count: int = 0
    reserved_count: int = 0
    observed_count: int = 0
    available_count: int = 0
    utilization_percent: float = 0.0
    duplicate_count: int = 0
    created_at: datetime


class IpAddressCreate(BaseModel):
    subnet_id: uuid.UUID
    ip_address: str = Field(min_length=2, max_length=64)
    status: Literal["reserved", "assigned", "available", "observed"] = "assigned"
    device_id: uuid.UUID | None = None
    interface_id: uuid.UUID | None = None
    mac_address: str | None = None
    hostname: str | None = None
    description: str | None = None


class IpAddressUpdate(BaseModel):
    status: Literal["reserved", "assigned", "available", "observed"] | None = None
    device_id: uuid.UUID | None = None
    interface_id: uuid.UUID | None = None
    mac_address: str | None = None
    hostname: str | None = None
    description: str | None = None


class IpAddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subnet_id: uuid.UUID
    device_id: uuid.UUID | None = None
    interface_id: uuid.UUID | None = None
    ip_address: str
    ip_version: int
    status: str
    mac_address: str | None = None
    hostname: str | None = None
    description: str | None = None
    device_name: str | None = None
    is_duplicate: bool = False
    updated_at: datetime


class IpAllocationHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ip_address: str
    action: str
    previous_status: str | None = None
    new_status: str
    device_name: str | None = None
    actor_email: str
    notes: str | None = None
    created_at: datetime


class DhcpRecordCreate(BaseModel):
    subnet_id: uuid.UUID
    scope_name: str = Field(min_length=1, max_length=120)
    range_start: str = Field(min_length=2, max_length=64)
    range_end: str = Field(min_length=2, max_length=64)
    lease_duration_seconds: int = Field(default=86400, ge=60)
    gateway: str | None = None
    dns_servers: list[str] = Field(default_factory=list)
    server_device_id: uuid.UUID | None = None
    is_active: bool = True
    notes: str | None = None


class DhcpRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subnet_id: uuid.UUID
    scope_name: str
    range_start: str
    range_end: str
    lease_duration_seconds: int
    gateway: str | None = None
    dns_servers: list[str] = Field(default_factory=list)
    server_device_id: uuid.UUID | None = None
    is_active: bool
    notes: str | None = None
    created_at: datetime


class VlanCreate(BaseModel):
    vlan_id: int = Field(ge=1, le=4094)
    name: str = Field(min_length=1, max_length=120)
    status: Literal["active", "planned", "deprecated"] = "active"
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    subnet_id: uuid.UUID | None = None
    gateway_ip: str | None = None
    description: str | None = None


class VlanUpdate(BaseModel):
    vlan_id: int | None = Field(default=None, ge=1, le=4094)
    name: str | None = None
    status: Literal["active", "planned", "deprecated"] | None = None
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    subnet_id: uuid.UUID | None = None
    gateway_ip: str | None = None
    description: str | None = None


class VlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    subnet_id: uuid.UUID | None = None
    vlan_id: int
    name: str
    status: str
    gateway_ip: str | None = None
    description: str | None = None
    subnet_cidr: str | None = None
    department_name: str | None = None
    device_count: int = 0
    access_port_count: int = 0
    trunk_port_count: int = 0
    created_at: datetime


class VlanChangeProposalCreate(BaseModel):
    device_id: uuid.UUID
    change_summary: str = Field(min_length=3, max_length=255)
    proposed_commands: str = Field(min_length=3)


class VlanChangeProposalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vlan_record_id: uuid.UUID
    device_id: uuid.UUID
    device_name: str | None = None
    change_summary: str
    proposed_commands: str
    status: str
    created_at: datetime
