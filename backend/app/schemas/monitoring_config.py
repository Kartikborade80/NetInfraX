import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MetricIngestItem(BaseModel):
    device_id: uuid.UUID
    status: Literal["online", "offline", "warning", "unknown", "maintenance"] = "online"
    cpu_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    memory_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    bandwidth_in_bps: int = Field(default=0, ge=0)
    bandwidth_out_bps: int = Field(default=0, ge=0)
    latency_ms: float | None = Field(default=None, ge=0.0)
    packet_loss_percent: float = Field(default=0.0, ge=0.0, le=100.0)
    temperature_c: float | None = None
    interface_errors: int = Field(default=0, ge=0)
    uptime_seconds: int = Field(default=0, ge=0)


class MetricIngestBatch(BaseModel):
    metrics: list[MetricIngestItem] = Field(min_length=1)


class MetricSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID
    status: str
    cpu_percent: float | None = None
    memory_percent: float | None = None
    bandwidth_in_bps: int
    bandwidth_out_bps: int
    latency_ms: float | None = None
    packet_loss_percent: float
    temperature_c: float | None = None
    interface_errors: int
    uptime_seconds: int
    is_demo: bool
    recorded_at: datetime


class AlertRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    alert_type: str = Field(min_length=2, max_length=64)
    metric_name: Literal["cpu_percent", "memory_percent", "latency_ms", "packet_loss_percent", "bandwidth_mbps"]
    operator: Literal["gt", "gte", "lt", "eq"] = "gt"
    threshold: float
    severity: Literal["info", "warning", "critical"] = "warning"
    auto_create_incident: bool = False
    is_enabled: bool = True


class AlertRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    alert_type: str
    metric_name: str
    operator: str
    threshold: float
    severity: str
    auto_create_incident: bool
    is_enabled: bool
    created_at: datetime


class MaintenanceWindowCreate(BaseModel):
    device_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=180)
    reason: str | None = None
    starts_at: datetime
    ends_at: datetime


class MaintenanceWindowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID | None = None
    title: str
    reason: str | None = None
    starts_at: datetime
    ends_at: datetime
    is_active: bool
    created_at: datetime


class AlertCreate(BaseModel):
    device_id: uuid.UUID | None = None
    alert_type: str
    severity: Literal["info", "warning", "critical"] = "warning"
    title: str = Field(min_length=2, max_length=200)
    message: str = Field(min_length=2)
    metric_value: float | None = None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID | None = None
    device_name: str | None = None
    alert_type: str
    severity: str
    title: str
    message: str
    status: str
    metric_value: float | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    channel: str
    severity: str
    title: str
    body: str
    is_read: bool
    created_at: datetime


class IncidentCommentCreate(BaseModel):
    comment_type: Literal["note", "troubleshooting", "escalation", "resolution"] = "note"
    body: str = Field(min_length=1)


class IncidentCommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    author_email: str
    comment_type: str
    body: str
    created_at: datetime


class IncidentCreate(BaseModel):
    alert_id: uuid.UUID | None = None
    device_id: uuid.UUID | None = None
    assigned_engineer_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=2)
    priority: Literal["low", "medium", "high", "critical"] = "medium"


class IncidentUpdate(BaseModel):
    assigned_engineer_id: uuid.UUID | None = None
    priority: Literal["low", "medium", "high", "critical"] | None = None
    status: Literal["open", "investigating", "escalated", "resolved", "closed"] | None = None
    resolution_notes: str | None = None


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_number: str
    alert_id: uuid.UUID | None = None
    device_id: uuid.UUID | None = None
    device_name: str | None = None
    assigned_engineer_id: uuid.UUID | None = None
    title: str
    description: str
    priority: str
    status: str
    escalation_level: int
    escalated_at: datetime | None = None
    resolved_at: datetime | None = None
    resolution_notes: str | None = None
    comments: list[IncidentCommentOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class BackupScheduleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    device_id: uuid.UUID | None = None
    config_types: list[Literal["running", "startup"]] = Field(default_factory=lambda: ["running", "startup"])
    cadence: Literal["hourly", "daily", "weekly"] = "daily"
    is_enabled: bool = True


class BackupScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    device_id: uuid.UUID | None = None
    config_types: list[str]
    cadence: str
    is_enabled: bool
    last_run_at: datetime | None = None
    created_at: datetime


class ConfigBackupCreate(BaseModel):
    device_id: uuid.UUID
    config_type: Literal["running", "startup"] = "running"
    content: str = Field(min_length=1)
    backup_method: Literal["manual", "scheduled", "collector"] = "manual"
    notes: str | None = None


class ConfigBackupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID
    device_name: str | None = None
    config_type: str
    version_number: int
    backup_method: str
    status: str
    checksum_sha256: str
    size_bytes: int
    has_changes_from_previous: bool
    notes: str | None = None
    created_at: datetime


class ConfigChangeRequestCreate(BaseModel):
    device_id: uuid.UUID
    request_type: Literal["edit", "restore"] = "edit"
    config_type: Literal["running", "startup"] = "running"
    title: str = Field(min_length=3, max_length=200)
    change_reason: str | None = None
    proposed_content: str | None = None
    target_backup_id: uuid.UUID | None = None


class ConfigChangeDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: str | None = None


class ConfigChangeRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID
    device_name: str | None = None
    target_backup_id: uuid.UUID | None = None
    request_type: str
    config_type: str
    title: str
    change_reason: str | None = None
    diff_preview: str
    status: str
    approval_comment: str | None = None
    applied_at: datetime | None = None
    created_at: datetime
