"""
queue_system/job_queue.py

Async in-memory job queue.

Status codes (from config):
  STATUS_PENDING =  0  → job is in queue, not yet processed
  STATUS_APPLIED =  1  → job successfully applied
  STATUS_FAILED  = -1  → job failed during apply

The queue holds Job objects internally.
Status mutations are reflected both in the queue's own registry dict
and propagated to job_manager helpers (for any persistent tracking).
"""

import asyncio
import logging
from typing import Dict, List, Optional

from career_ops_backend.auto_apply.database.schema import Job
from career_ops_backend.config import STATUS_APPLIED, STATUS_FAILED, STATUS_PENDING

logger = logging.getLogger(__name__)


class JobQueue:
    """
    Thread-safe async FIFO queue for managing job applications.

    Internal data structures:
      _queue        asyncio.Queue  — ordered FIFO of Job objects
      _registry     dict[job_id → Job]  — fast status lookup by id
                    includes jobs that were dequeued (for full history)
    """

    def __init__(self) -> None:
        self._queue: asyncio.Queue[Job] = asyncio.Queue()
        # Registry tracks ALL jobs that ever passed through (for status checks)
        self._registry: Dict[int, Job] = {}
        logger.info("JobQueue initialised.")

    # ── Enqueue ───────────────────────────────────────────────────────────────

    async def enqueue(self, job: Job) -> None:
        """
        Add a single job to the queue with STATUS_PENDING.
        If the job is already in the queue (same id), it is skipped
        to avoid duplicate applications.

        Args:
            job: A Job object (from database/schema.py).
        """
        if job.id in self._registry:
            existing_status = self._registry[job.id].status
            if existing_status == STATUS_PENDING:
                logger.warning(
                    f"Job [{job.id}] '{job.title}' @ {job.company_name} "
                    f"is already in the queue — skipping duplicate enqueue."
                )
                return
            elif existing_status == STATUS_APPLIED:
                logger.warning(
                    f"Job [{job.id}] '{job.title}' @ {job.company_name} "
                    f"was already applied — skipping."
                )
                return

        # Set status to pending and register
        job.status = STATUS_PENDING
        self._registry[job.id] = job
        await self._queue.put(job)

        logger.info(
            f"[ENQUEUE] Job [{job.id}] '{job.title}' @ {job.company_name} "
            f"| Queue size: {self._queue.qsize()}"
        )

    async def enqueue_batch(self, jobs: List[Job]) -> int:
        """
        Enqueue a list of jobs. Returns count of jobs actually added
        (skips duplicates and already-applied jobs).

        Args:
            jobs: List of Job objects.

        Returns:
            Number of jobs successfully enqueued.
        """
        added = 0
        for job in jobs:
            before = self._queue.qsize()
            await self.enqueue(job)
            if self._queue.qsize() > before:
                added += 1
        logger.info(f"[BATCH ENQUEUE] {added}/{len(jobs)} jobs added to queue.")
        return added

    # ── Dequeue ───────────────────────────────────────────────────────────────

    async def dequeue(self) -> Optional[Job]:
        """
        Remove and return the next job from the queue (FIFO).
        Returns None immediately if the queue is empty (non-blocking).

        The job remains in _registry with its final status
        so callers can check history.
        """
        if self._queue.empty():
            return None
        job = await self._queue.get()
        self._queue.task_done()
        logger.info(
            f"[DEQUEUE] Job [{job.id}] '{job.title}' @ {job.company_name} "
            f"| Remaining: {self._queue.qsize()}"
        )
        return job

    async def dequeue_blocking(self, timeout: float = 30.0) -> Optional[Job]:
        """
        Wait up to `timeout` seconds for the next job.
        Returns None on timeout.

        Args:
            timeout: Seconds to wait before giving up.
        """
        try:
            job = await asyncio.wait_for(self._queue.get(), timeout=timeout)
            self._queue.task_done()
            logger.info(
                f"[DEQUEUE] Job [{job.id}] '{job.title}' @ {job.company_name}"
            )
            return job
        except asyncio.TimeoutError:
            logger.debug("dequeue_blocking timed out — queue still empty.")
            return None

    # ── Status mutations ──────────────────────────────────────────────────────

    async def mark_applied(self, job_id: int) -> None:
        """
        Mark a job as STATUS_APPLIED (1) in the registry.
        Called by the pipeline after a successful confirmed submission.
        """
        if job_id not in self._registry:
            logger.error(f"Cannot mark job [{job_id}] as applied — not found in registry.")
            return
        self._registry[job_id].status = STATUS_APPLIED
        logger.info(f"[STATUS] Job [{job_id}] → APPLIED ✅")

    async def mark_failed(self, job_id: int, reason: str = "") -> None:
        """
        Mark a job as STATUS_FAILED (-1) in the registry.
        Called by the pipeline on error.
        """
        if job_id not in self._registry:
            logger.error(f"Cannot mark job [{job_id}] as failed — not found in registry.")
            return
        self._registry[job_id].status = STATUS_FAILED
        logger.warning(f"[STATUS] Job [{job_id}] → FAILED ❌  Reason: {reason or 'unknown'}")

    # ── Inspection ────────────────────────────────────────────────────────────

    def is_empty(self) -> bool:
        """Return True if the queue has no pending jobs."""
        return self._queue.empty()

    @property
    def size(self) -> int:
        """Number of jobs currently waiting in the queue."""
        return self._queue.qsize()

    def get_status(self, job_id: int) -> Optional[int]:
        """
        Get the current status of a specific job by id.

        Returns:
            STATUS_PENDING, STATUS_APPLIED, STATUS_FAILED, or None if unknown.
        """
        job = self._registry.get(job_id)
        return job.status if job else None

    def get_queue_status(self) -> List[dict]:
        """
        Snapshot of all jobs that have passed through this queue,
        with their current status.

        Returns:
            List of dicts with keys: job_id, title, company_name,
            apply_url, location, status, status_label.
        """
        status_labels = {
            STATUS_PENDING: "pending",
            STATUS_APPLIED: "applied",
            STATUS_FAILED:  "failed",
        }
        result = []
        for job in self._registry.values():
            result.append({
                "job_id":       job.id,
                "title":        job.title,
                "company_name": job.company_name,
                "apply_url":    job.apply_url,
                "location":     job.location,
                "status":       job.status,
                "status_label": status_labels.get(job.status, "unknown"),
            })
        # Sort by job_id for stable output
        result.sort(key=lambda x: x["job_id"])
        return result

    def get_pending(self) -> List[dict]:
        """Return only the jobs that are still STATUS_PENDING."""
        return [j for j in self.get_queue_status() if j["status"] == STATUS_PENDING]

    def get_summary(self) -> dict:
        """High-level counts across all status categories."""
        all_statuses = [j.status for j in self._registry.values()]
        return {
            "total":   len(all_statuses),
            "pending": all_statuses.count(STATUS_PENDING),
            "applied": all_statuses.count(STATUS_APPLIED),
            "failed":  all_statuses.count(STATUS_FAILED),
            "queue_depth": self.size,
        }
