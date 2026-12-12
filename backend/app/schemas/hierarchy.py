import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    industry: str | None = None
    domain: str | None = None
    contact_email: str | None = None
    phone: str | None = None
    address: str | None = None
    settings_json: dict | None = None


class BranchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    code: str = Field(min_length=1, max_length=40)
    city: str | None = None
    state: str | None = None
    country: str | None = None
    address: str | None = None
    timezone: str = "UTC"
    description: str | None = None


class BranchUpdate(BaseModel):
    name: str | None = None
    code: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    address: str | None = None
    timezone: str | None = None
    description: str | None = None


class BranchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    code: str
    city: str | None = None
    state: str | None = None
    country: str | None = None
    address: str | None = None
    timezone: str
    description: str | None = None
    created_at: datetime


class BuildingCreate(BaseModel):
    branch_id: uuid.UUID
    name: str = Field(min_length=1, max_length=160)
    code: str = Field(min_length=1, max_length=40)
    address: str | None = None
    total_floors: int = Field(default=1, ge=1, le=200)
    description: str | None = None


class BuildingUpdate(BaseModel):
    branch_id: uuid.UUID | None = None
    name: str | None = None
    code: str | None = None
    address: str | None = None
    total_floors: int | None = Field(default=None, ge=1, le=200)
    description: str | None = None


class BuildingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID
    name: str
    code: str
    address: str | None = None
    total_floors: int
    description: str | None = None
    created_at: datetime


class FloorCreate(BaseModel):
    building_id: uuid.UUID
    floor_number: int = 1
    name: str = Field(min_length=1, max_length=160)
    description: str | None = None


class FloorUpdate(BaseModel):
    building_id: uuid.UUID | None = None
    floor_number: int | None = None
    name: str | None = None
    description: str | None = None


class FloorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    building_id: uuid.UUID
    floor_number: int
    name: str
    description: str | None = None
    created_at: datetime


class DepartmentCreate(BaseModel):
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    code: str = Field(min_length=1, max_length=40)
    location_type: Literal["department", "computer_lab", "server_room", "data_center"] = "department"
    head_name: str | None = None
    description: str | None = None


class DepartmentUpdate(BaseModel):
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    name: str | None = None
    code: str | None = None
    location_type: Literal["department", "computer_lab", "server_room", "data_center"] | None = None
    head_name: str | None = None
    description: str | None = None


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    name: str
    code: str
    location_type: str
    head_name: str | None = None
    description: str | None = None
    created_at: datetime
