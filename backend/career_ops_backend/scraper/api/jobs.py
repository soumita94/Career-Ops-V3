from fastapi import APIRouter

from career_ops_backend.scraper.services.search_service import search_jobs


router = APIRouter()


@router.get("/search")
def search(keyword: str):
    jobs = search_jobs(keyword)

    return [
        {
            "id": j.id,
            "title": j.title,
            "company_name": j.company_name,
            "ats": j.ats,
            "apply_url": j.apply_url,
            "company_url": j.company_url,
            "location_type": j.location_type,
            "location": j.location,
        }
        for j in jobs
    ]
