"""Background task that periodically re-parses posted_text into posted_date
for any jobs where parsing previously failed (e.g. scraper returned an
unusual format). Runs every hour as a safety net — display freshness itself
comes from computing the relative string on every API read, not from this job.
"""

import asyncio
import logging

from career_ops_backend.database.session import SessionLocal
from career_ops_backend.database.models import Job
from career_ops_backend.scraper.services.time_parser import parse_posted_text

logger = logging.getLogger(__name__)

REFRESH_INTERVAL_SECONDS = 60 * 60  # 1 hour


async def refresh_posted_dates_once() -> int:
    """Finds jobs with posted_text set but posted_date still null, and
    attempts to re-parse them. Returns count of rows updated."""
    db = SessionLocal()
    updated = 0
    try:
        stale_jobs = (
            db.query(Job)
            .filter(Job.posted_text.isnot(None), Job.posted_date.is_(None))
            .limit(500)
            .all()
        )
        for job in stale_jobs:
            parsed = parse_posted_text(job.posted_text)
            if parsed:
                job.posted_date = parsed
                updated += 1
        if updated:
            db.commit()
            logger.info("Posted-date refresher: updated %s job(s)", updated)
    finally:
        db.close()
    return updated


async def run_posted_time_refresher_loop() -> None:
    """Long-running loop — call this once from app startup as a background task."""
    while True:
        try:
            await refresh_posted_dates_once()
        except Exception:
            logger.exception("Posted-date refresher failed")
        await asyncio.sleep(REFRESH_INTERVAL_SECONDS)