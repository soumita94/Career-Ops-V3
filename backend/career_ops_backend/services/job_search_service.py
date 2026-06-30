"""Search service for jobs."""

from sqlalchemy.orm import Session

from career_ops_backend.database.models import Job
from career_ops_backend.database.repository import JobRepository
from career_ops_backend.scraper.services.time_parser import format_relative_time


def serialize_job(job: Job) -> dict[str, object]:
    return {
        "id": job.id,
        "company_name": job.company_name,
        "title": job.title,
        "location": job.location,
        "location_type": job.location_type,
        "apply_url": job.apply_url,
        "company_url": job.company_url,
        "ats": job.ats,
        "industry": job.industry,
        "posted_date": job.posted_date.isoformat() if job.posted_date else None,
        "posted_text": format_relative_time(job.posted_date) or job.posted_text,
    }


def search_jobs(
    db: Session,
    *,
    keyword: str | None = None,
    company_name: str | None = None,
    location: str | None = None,
    location_type: str | None = None,
    ats: str | None = None,
    industry: str | None = None,
    posted_within_hours: int | None = None,
    page: int = 1,
    limit: int = 20,
    sort: str = "newest",
) -> dict[str, object]:
    repository = JobRepository(db)
    jobs, total = repository.search_jobs(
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
    return {
        "page": page,
        "limit": limit,
        "total": total,
        "jobs": [serialize_job(job) for job in jobs],
    }