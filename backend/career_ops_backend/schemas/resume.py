"""Pydantic schemas for resumes."""

from datetime import datetime

from pydantic import BaseModel, HttpUrl


class ResumeUploadResponse(BaseModel):
    success: bool
    resume_url: HttpUrl


class ResumeResponse(BaseModel):
    profile_id: int
    resume_url: HttpUrl
    uploaded_at: datetime

