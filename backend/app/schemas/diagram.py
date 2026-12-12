import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DiagramCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    description: str | None = None
    diagram_type: Literal["physical", "logical"] = "logical"
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    nodes_json: list[dict] = Field(default_factory=list)
    edges_json: list[dict] = Field(default_factory=list)
    viewport_json: dict = Field(default_factory=lambda: {"x": 0, "y": 0, "zoom": 1})


class DiagramUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    diagram_type: Literal["physical", "logical"] | None = None
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    nodes_json: list[dict] | None = None
    edges_json: list[dict] | None = None
    viewport_json: dict | None = None
    autosave: bool = False
    save_version: bool = False
    change_note: str | None = None


class DiagramVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    diagram_id: uuid.UUID
    version_number: int
    change_note: str | None = None
    nodes_json: list[dict]
    edges_json: list[dict]
    viewport_json: dict
    created_by_id: uuid.UUID | None = None
    created_at: datetime


class DiagramOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    created_by_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    diagram_type: str
    nodes_json: list[dict]
    edges_json: list[dict]
    viewport_json: dict
    current_version: int
    last_autosaved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
