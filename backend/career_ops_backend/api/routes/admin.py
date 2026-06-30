"""Admin routes for scraper sync."""

import logging

from fastapi import APIRouter

from career_ops_backend.scraper.schemas.job_schema import CompanyInput
from career_ops_backend.scraper.services.sync_service import sync_company


router = APIRouter(prefix="/api/admin", tags=["Admin"])
logger = logging.getLogger(__name__)


@router.post("/sync")
async def sync(data: CompanyInput) -> dict[str, int | bool]:
    try:
        result = await sync_company(data.company_url)
        failed = 1 if result.get("errors", 0) else 0
        return {
            "success": failed == 0,
            "companies_processed": 1,
            "jobs_inserted": int(result.get("inserted", 0)),
            "jobs_updated": int(result.get("updated", 0)),
            "failed": failed,
        }
    except Exception:
        logger.exception("Admin scraper sync failed for %s", data.company_url)
        return {
            "success": False,
            "companies_processed": 0,
            "jobs_inserted": 0,
            "jobs_updated": 0,
            "failed": 1,
        }
