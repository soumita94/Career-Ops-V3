"""Schemas for auto-apply endpoints."""

from datetime import datetime

from pydantic import BaseModel


class ApplyStartRequest(BaseModel):
    profile_id: int
    job_id: int


class ApplyStartResponse(BaseModel):
    application_id: str
    status: str


class ApplyStatusResponse(BaseModel):
    application_id: str
    status: str
    job_title: str | None
    company: str | None
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None


class ApplyHistoryItem(BaseModel):
    application_id: str
    company_name: str | None
    job_title: str | None
    status: str
    started_at: datetime | None
    finished_at: datetime | None


class ApplyDetailsResponse(BaseModel):
    application_id: str
    profile: dict
    job: dict
    status: str
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None
