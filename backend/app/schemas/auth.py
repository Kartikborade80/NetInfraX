import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    display_name: str
    description: str | None = None
    permissions: list[str]
    is_system: bool


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    industry: str | None = None
    domain: str | None = None
    contact_email: str | None = None
    phone: str | None = None
    address: str | None = None
    environment_mode: str
    is_demo: bool
    is_active: bool
    settings_json: dict = Field(default_factory=dict)
    created_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID | None = None
    email: str
    full_name: str
    job_title: str | None = None
    phone: str | None = None
    is_active: bool
    mfa_enabled: bool
    theme_preference: str
    last_login_at: datetime | None = None
    role: RoleOut
    organization: OrganizationOut | None = None


class RegisterOrganizationRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=160)
    industry: str | None = Field(default=None, max_length=120)
    domain: str | None = Field(default=None, max_length=160)
    admin_full_name: str = Field(min_length=2, max_length=160)
    admin_email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    environment_mode: Literal["production", "lab"] = "production"
    seed_lab_topology: bool = False


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class MFAVerifyRequest(BaseModel):
    mfa_token: str
    code: str = Field(min_length=6, max_length=10)


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    mfa_required: bool = False
    mfa_token: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    user: UserOut | None = None


class MFASetupResponse(BaseModel):
    secret: str
    provisioning_uri: str


class MFAEnableRequest(BaseModel):
    secret: str
    code: str = Field(min_length=6, max_length=10)


class MFADisableRequest(BaseModel):
    password: str


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    job_title: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=60)
    theme_preference: Literal["dark", "light"] | None = None


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ip_address: str | None = None
    user_agent: str | None = None
    expires_at: datetime
    revoked_at: datetime | None = None
    created_at: datetime
