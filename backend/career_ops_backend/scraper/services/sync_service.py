import logging

from career_ops_backend.database.repository import JobRepository


logger = logging.getLogger(__name__)


async def sync_company(company_url):
    from career_ops_backend.scraper.agents.browser_use_agent import extract_jobs

    jobs_data = await extract_jobs(company_url)

    if isinstance(jobs_data, list):
        jobs_data = {"jobs": jobs_data}
    elif jobs_data is None:
        jobs_data = {"jobs": []}
    elif not isinstance(jobs_data, dict):
        jobs_data = {"jobs": []}

    print("JOBS DATA:")
    print(jobs_data)

    jobs = jobs_data.get("jobs", [])

    print("COUNT:", len(jobs))

    from career_ops_backend.database.session import SessionLocal

    db = SessionLocal()
    try:
        repository = JobRepository(db)
        result = repository.bulk_insert_jobs(
            [
                {
                    **job,
                    "company_url": job.get("company_url") or company_url,
                }
                for job in jobs
            ]
        )
        logger.info(
            "Scraper sync complete for %s. inserted=%s updated=%s skipped=%s errors=%s",
            company_url,
            result["inserted"],
            result["updated"],
            result["skipped"],
            result["errors"],
        )
    finally:
        db.close()

    return {
        "inserted": result["inserted"],
        "updated": result["updated"],
        "skipped": result["skipped"],
        "errors": result["errors"],
        "total_jobs": len(jobs),
    }
