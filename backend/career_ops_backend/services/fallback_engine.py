"""Fallback engine triggered when a job's apply_url returns a non-2xx
status. Re-scrapes the ENTIRE company (not just the one job) and updates
the database via the existing upsert logic in sync_service.
"""

import logging

from career_ops_backend.scraper.services.sync_service import sync_company

logger = logging.getLogger(__name__)


async def rescrape_company_for_job(company_url: str) -> dict:
    """Re-runs the scraper for the whole company and upserts results.

    Returns the same shape sync_company() returns:
    { inserted, updated, skipped, errors, total_jobs }
    """
    logger.info("Fallback engine: re-scraping company %s due to dead job link", company_url)
    result = await sync_company(company_url)
    logger.info(
        "Fallback engine finished for %s — inserted=%s updated=%s skipped=%s errors=%s",
        company_url,
        result["inserted"],
        result["updated"],
        result["skipped"],
        result["errors"],
    )
    return result