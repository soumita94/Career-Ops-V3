from pydantic import BaseModel
from typing import Optional


# -------------------------------
# Admin Request
# -------------------------------

class CompanyInput(BaseModel):
    company_url: str


# -------------------------------
# Job Response
# -------------------------------

class JobResponse(BaseModel):
    id: Optional[int] = None
    company_name: str
    ATS: Optional[str] = None
    title: str
    apply_url: str
    location_type: Optional[str] = None
    location: Optional[str] = None
    company_url: str

    class Config:
        from_attributes = True


# -------------------------------
# Search Response
# -------------------------------

class JobListResponse(BaseModel):
    total_jobs: int
    jobs: list[JobResponse]


# -------------------------------
# Sync Response
# -------------------------------

class SyncResponse(BaseModel):
    inserted: int
    total_jobs: int


# -------------------------------
# Search Query
# -------------------------------

class JobSearchQuery(BaseModel):
    keyword: Optional[str] = None
    company_name: Optional[str] = None
    location: Optional[str] = None
    location_type: Optional[str] = None