"""
database/job_manager.py

All database operations against career_ops.db (SQLite).
The DB schema is read-only for job data; status is tracked in-memory by the
queue system, so we do NOT alter the DB schema.  If you later want persistent
status, add a `status INTEGER DEFAULT 0` column to the jobs table and uncomment
the update helpers below.
"""

import sqlite3
import logging
from typing import List, Optional
from contextlib import contextmanager

from career_ops_backend.auto_apply.database.schema import Job
from career_ops_backend.config import JOB_DB_PATH

logger = logging.getLogger(__name__)


# ── Connection helper ─────────────────────────────────────────────────────────

@contextmanager
def get_connection():
    """Context-managed SQLite connection."""
    conn = sqlite3.connect(str(JOB_DB_PATH))
    conn.row_factory = sqlite3.Row   # dict-like access
    try:
        yield conn
    finally:
        conn.close()


# ── Row → Model ───────────────────────────────────────────────────────────────

def _row_to_job(row: sqlite3.Row) -> Job:
    return Job(
        id=row["id"],
        company_name=row["company_name"] or "",
        title=row["title"] or "",
        apply_url=row["apply_url"] or "",
        location=row["location"],
        company_url=row["company_url"],
        status=0,  # default pending; runtime queue manages this
    )


# ── Read operations ───────────────────────────────────────────────────────────

def load_all_jobs() -> List[Job]:
    """Return every job row from the database."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, company_name, title, apply_url, location, company_url FROM jobs"
        ).fetchall()
    jobs = [_row_to_job(r) for r in rows]
    logger.info(f"Loaded {len(jobs)} jobs from database.")
    return jobs


def get_job_by_id(job_id: int) -> Optional[Job]:
    """Fetch a single job by its primary key."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, company_name, title, apply_url, location, company_url "
            "FROM jobs WHERE id = ?",
            (job_id,),
        ).fetchone()
    if row is None:
        logger.warning(f"Job id={job_id} not found in database.")
        return None
    return _row_to_job(row)


def search_jobs(keyword: str, limit: int = 50) -> List[Job]:
    """
    Simple keyword search across title and company_name.
    Useful for filtering relevant jobs before queuing.
    """
    pattern = f"%{keyword}%"
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, company_name, title, apply_url, location, company_url "
            "FROM jobs WHERE title LIKE ? OR company_name LIKE ? LIMIT ?",
            (pattern, pattern, limit),
        ).fetchall()
    results = [_row_to_job(r) for r in rows]
    logger.info(f"Search '{keyword}' returned {len(results)} jobs.")
    return results


def get_jobs_paginated(offset: int = 0, limit: int = 20) -> List[Job]:
    """Return a page of jobs — handy for the queue to drip-feed jobs."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, company_name, title, apply_url, location, company_url "
            "FROM jobs LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [_row_to_job(r) for r in rows]


def count_jobs() -> int:
    """Return total number of jobs in the DB."""
    with get_connection() as conn:
        return conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
