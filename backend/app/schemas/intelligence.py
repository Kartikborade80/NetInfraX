import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AiAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    conversation_id: uuid.UUID | None = None


class AiMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    citations_json: list[str] = Field(default_factory=list)
    provider_used: str | None = None
    created_at: datetime


class AiConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    provider_used: str
    messages: list[AiMessageOut] = Field(default_factory=list)
    created_at: datetime


class WhatIfSimulationRequest(BaseModel):
    failed_device_ids: list[uuid.UUID] = Field(default_factory=list)
    failed_link_pairs: list[list[str]] = Field(default_factory=list)
    added_redundant_links: list[list[str]] = Field(default_factory=list)


class ReportGenerateRequest(BaseModel):
    report_type: str
    export_format: Literal["pdf", "xlsx", "csv"] = "pdf"


class ReportScheduleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    report_type: str
    export_format: Literal["pdf", "xlsx", "csv"] = "pdf"
    cadence: Literal["daily", "weekly", "monthly"] = "weekly"
    recipient_emails: list[str] = Field(default_factory=list)


class ReportScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    report_type: str
    export_format: str
    cadence: str
    recipient_emails: list[str]
    is_enabled: bool
    last_sent_at: datetime | None = None
    created_at: datetime


class GeneratedReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_type: str
    title: str
    export_format: str
    size_bytes: int
    created_at: datetime
