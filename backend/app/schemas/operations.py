import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CollectorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    branch_id: uuid.UUID | None = None
    environment_mode: Literal["production", "lab"] | None = None
    capabilities: list[str] = Field(default_factory=lambda: ["snmpv3", "lldp", "cdp", "ssh", "icmp"])


class CollectorCreatedOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    name: str
    agent_identifier: str
    token_prefix: str
    plaintext_token: str
    status: str
    environment_mode: str
    is_demo: bool
    created_at: datetime


class CollectorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    name: str
    agent_identifier: str
    token_prefix: str
    status: str
    environment_mode: str
    is_demo: bool
    host_ip: str | None = None
    host_os: str | None = None
    agent_version: str
    queued_offline_events: int
    last_heartbeat_at: datetime | None = None
    capabilities_json: list[str] = Field(default_factory=list)
    created_at: datetime


class CollectorHeartbeatRequest(BaseModel):
    host_ip: str | None = None
    host_os: str | None = None
    agent_version: str = "0.1.0"
    queued_offline_events: int = 0
    capabilities: list[str] | None = None


class DeviceCredentialUpsert(BaseModel):
    protocol: Literal["ssh", "telnet", "api"] = "ssh"
    ssh_port: int = Field(default=22, ge=1, le=65535)
    username: str = Field(min_length=1, max_length=120)
    password: str | None = None
    private_key: str | None = None
    enable_secret: str | None = None
    snmp_version: Literal["v3", "v2c"] = "v3"
    snmp_v3_user: str | None = None
    snmp_v3_auth: str | None = None
    snmp_v3_priv: str | None = None
    vendor_driver: str | None = None


class DeviceCredentialStatusOut(BaseModel):
    configured: bool
    protocol: str | None = None
    ssh_port: int | None = None
    has_password: bool = False
    has_private_key: bool = False
    snmp_version: str | None = None
    vendor_driver: str | None = None


class DiscoveryScopeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    collector_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    cidr_ranges: list[str] = Field(min_length=1)
    protocols: list[str] = Field(default_factory=lambda: ["snmpv3", "lldp", "cdp", "icmp"])
    schedule_cron: str = "manual"
    is_authorized: bool = True
    snmpv3_username: str | None = None
    snmpv3_auth_protocol: str | None = "SHA"
    snmpv3_priv_protocol: str | None = "AES"


class DiscoveryScopeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    collector_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    name: str
    cidr_ranges: list[str]
    protocols: list[str]
    schedule_cron: str
    is_authorized: bool
    snmpv3_auth_protocol: str | None = None
    snmpv3_priv_protocol: str | None = None
    last_run_at: datetime | None = None
    created_at: datetime


class DiscoveredDevicePayload(BaseModel):
    name: str
    hostname: str | None = None
    device_type: str = "switch"
    manufacturer: str | None = None
    model_number: str | None = None
    management_ip: str | None = None
    mac_address: str | None = None
    os_name: str | None = None
    firmware_version: str | None = None
    status: Literal["online", "offline", "warning", "unknown"] = "online"
    interfaces: list[dict] = Field(default_factory=list)


class DiscoveredNeighborPayload(BaseModel):
    local_hostname: str
    local_port: str | None = None
    remote_hostname: str
    remote_ip: str | None = None
    remote_port: str | None = None
    protocol: Literal["lldp", "cdp", "snmp", "arp"] = "lldp"
    verified: bool = True
    confidence_note: str | None = None


class DiscoveryIngestPayload(BaseModel):
    devices: list[DiscoveredDevicePayload] = Field(default_factory=list)
    neighbors: list[DiscoveredNeighborPayload] = Field(default_factory=list)
    error_message: str | None = None


class DiscoveredNeighborOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    discovery_run_id: uuid.UUID
    local_device_id: uuid.UUID | None = None
    remote_device_id: uuid.UUID | None = None
    local_hostname: str
    local_port: str | None = None
    remote_hostname: str
    remote_ip: str | None = None
    remote_port: str | None = None
    protocol: str
    verification_status: str
    confidence_note: str | None = None


class DiscoveryRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    scope_id: uuid.UUID
    collector_id: uuid.UUID | None = None
    status: str
    progress_percent: int
    discovered_devices_count: int
    new_devices_count: int
    disconnected_devices_count: int
    unverified_links_count: int
    summary_json: dict = Field(default_factory=dict)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None
    neighbors: list[DiscoveredNeighborOut] = Field(default_factory=list)
    created_at: datetime


class TroubleshootingCreate(BaseModel):
    operation: Literal["ping", "traceroute", "dns_lookup", "connectivity_test", "interface_status"]
    target: str = Field(min_length=1, max_length=255)
    collector_id: uuid.UUID | None = None
    device_id: uuid.UUID | None = None


class TroubleshootingResultSubmit(BaseModel):
    status: Literal["completed", "failed"] = "completed"
    output_text: str
    result_json: dict = Field(default_factory=dict)


class TroubleshootingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    collector_id: uuid.UUID | None = None
    device_id: uuid.UUID | None = None
    operation: str
    target: str
    status: str
    output_text: str | None = None
    result_json: dict = Field(default_factory=dict)
    completed_at: datetime | None = None
    created_at: datetime


class SshSessionCreate(BaseModel):
    device_id: uuid.UUID
    collector_id: uuid.UUID | None = None
    timeout_minutes: int = Field(default=15, ge=1, le=120)
    read_only: bool | None = None


class SshCommandRequest(BaseModel):
    command: str = Field(min_length=1, max_length=500)
    approval_confirmed: bool = False


class SshActivityLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_email: str
    command: str
    was_blocked: bool
    requires_approval: bool
    output_preview: str | None = None
    created_at: datetime


class SshSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID
    collector_id: uuid.UUID | None = None
    user_email: str
    is_read_only: bool
    status: str
    timeout_minutes: int
    expires_at: datetime
    closed_at: datetime | None = None
    activity_logs: list[SshActivityLogOut] = Field(default_factory=list)
    created_at: datetime
