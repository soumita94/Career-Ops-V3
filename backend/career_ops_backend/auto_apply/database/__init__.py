"""Auto-apply database helpers."""

from career_ops_backend.auto_apply.database.schema import Job, JobQueueItem
from career_ops_backend.auto_apply.database.job_manager import (
    load_all_jobs,
    get_job_by_id,
    search_jobs,
    get_jobs_paginated,
    count_jobs,
)

__all__ = [
    "Job",
    "JobQueueItem",
    "load_all_jobs",
    "get_job_by_id",
    "search_jobs",
    "get_jobs_paginated",
    "count_jobs",
]
