"""Job search routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from career_ops_backend.api.dependencies.database import get_db
from career_ops_backend.services.job_search_service import search_jobs


router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


@router.get("/search")
def search(
    keyword: str | None = None,
    company_name: str | None = None,
    location: str | None = None,
    location_type: str | None = None,
    ats: str | None = None,
    industry: str | None = None,
    posted_within_hours: int | None = Query(default=None, description="Filter jobs posted within the last N hours"),
    page: int = 1,
    limit: int = 20,
    sort: str = "newest",
    db: Session = Depends(get_db),
):
    return search_jobs(
        db,
        keyword=keyword,
        company_name=company_name,
        location=location,
        location_type=location_type,
        ats=ats,
        industry=industry,
        posted_within_hours=posted_within_hours,
        page=page,
        limit=limit,
        sort=sort,
    )