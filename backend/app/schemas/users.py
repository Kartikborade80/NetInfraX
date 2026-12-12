import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.auth import RoleOut


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    role_name: str
    job_title: str | None = None
    phone: str | None = None


class UserUpdate(BaseModel):
    full_name: str | None = None
    role_name: str | None = None
    job_title: str | None = None
    phone: str | None = None
    is_active: bool | None = None


class UserAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID | None = None
    email: str
    full_name: str
    job_title: str | None = None
    phone: str | None = None
    is_active: bool
    mfa_enabled: bool
    last_login_at: datetime | None = None
    created_at: datetime
    role: RoleOut


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    actor_email: str
    action: str
    resource_type: str
    resource_id: str | None = None
    summary: str
    details_json: dict = Field(default_factory=dict)
    ip_address: str | None = None
    created_at: datetime


class DashboardSummaryOut(BaseModel):
    organization_name: str
    environment_mode: str
    is_demo: bool
    total_devices: int
    total_routers: int
    total_switches: int
    total_firewalls: int
    total_servers: int
    online_devices: int
    offline_devices: int
    warning_devices: int
    unknown_devices: int
    maintenance_devices: int
    active_collectors: int
    total_branches: int
    total_buildings: int
    total_floors: int
    total_departments: int
    total_diagrams: int
    total_connections: int
    total_vlans: int
    ip_utilization_percent: float
    active_incidents: int
    critical_alerts: int
    network_availability_percent: float
    recent_audit_logs: list[AuditLogOut] = Field(default_factory=list)
