"""
database/schema.py — Pydantic models mirroring the career_ops.db schema.
"""

from pydantic import BaseModel, HttpUrl
from typing import Optional


class Job(BaseModel):
    id: int
    company_name: str
    title: str
    apply_url: str
    location: Optional[str] = None
    company_url: Optional[str] = None
    # Runtime-only status field (not stored in DB, managed by queue)
    status: int = 0   # 0 = pending, 1 = applied, -1 = failed

    class Config:
        from_attributes = True


class JobQueueItem(BaseModel):
    """Lightweight item stored in the in-memory queue."""
    job_id: int
    company_name: str
    title: str
    apply_url: str
    status: int = 0
