"""
queue_system/pipeline.py

ApplyPipeline orchestrates a single job application end-to-end.

Three-stage human-in-the-loop flow:

  Stage 1 — run_single(job)
    → RAG data → browser agent → one of:
        "ready_to_submit"    → store in _pending_confirmations, notify user
        "needs_email_verify" → store in _pending_email_verify, notify user to check inbox
        "error"              → mark failed

  Stage 2 (only when signup happened) — confirm_email_verified(job_id)
    → Agent resumes session, fills form → moves to _pending_confirmations

  Stage 3 — confirm_submit(job_id)
    → Agent clicks submit → mark APPLIED

Status transitions:
  pending → needs_email_verify → ready_to_submit → submitted/applied
  pending → ready_to_submit → submitted/applied
  pending → error/failed
"""

import asyncio
import logging
from typing import Callable, Awaitable, Optional, Any, List

from career_ops_backend.auto_apply.database.job_manager import get_job_by_id
from career_ops_backend.auto_apply.database.schema import Job
from career_ops_backend.auto_apply.queue_system.job_queue import JobQueue
from career_ops_backend.config import STATUS_APPLIED, STATUS_FAILED

logger = logging.getLogger(__name__)

NotifyCallback = Callable[[dict], Awaitable[None]]


class ApplyPipeline:
    """
    Orchestrates job applications from queue through to submission.

    Args:
        queue:         Shared JobQueue instance.
        rag_retriever: The rag.retriever module.
        browser_agent: An instance of JobApplicationAgent.
        notify_cb:     Optional async callback for user notifications.
                       Called on "ready_to_submit" and "needs_email_verify".
                       Signature: async def cb(result: dict) -> None
    """

    def __init__(
        self,
        queue: JobQueue,
        rag_retriever: Any,
        browser_agent: Any,
        notify_cb: Optional[NotifyCallback] = None,
    ) -> None:
        self.queue     = queue
        self.rag       = rag_retriever
        self.agent     = browser_agent
        self.notify_cb = notify_cb

        # job_id → session_id, for jobs awaiting email verification
        self._pending_email_verify: dict[int, str] = {}

        # job_id → session_id, for jobs awaiting final submit confirmation
        self._pending_confirmations: dict[int, str] = {}

        logger.info("ApplyPipeline initialised.")

    # ── Stage 1: run a job through RAG + browser agent ────────────────────────

    async def run_single(self, job: Job) -> dict:
        """
        Execute the application workflow for one job.

        Returns:
          {"job_id": int, "status": "ready_to_submit"|"needs_email_verify"|"error",
           "session_id": str|None, "message": str}
        """
        logger.info(f"━━━ [{job.id}] '{job.title}' @ {job.company_name} ━━━")

        # ── Step 1: RAG ───────────────────────────────────────────────────────
        try:
            user_profile = self.rag.get_full_user_profile()
            user_context = self.rag.get_user_context(
                job_title=job.title,
                company=job.company_name,
            )
            logger.info(
                f"[{job.id}] RAG ready — "
                f"profile: {len(user_profile)}c, context: {len(user_context)}c"
            )
        except Exception as e:
            logger.error(f"[{job.id}] RAG failed: {e}")
            await self.queue.mark_failed(job.id, reason=str(e))
            return self._error_result(job.id, f"RAG retrieval failed: {e}")

        # ── Step 2: Browser agent ─────────────────────────────────────────────
        try:
            agent_result: dict = await self.agent.apply(
                job=job,
                user_profile=user_profile,
                user_context=user_context,
            )
        except Exception as e:
            logger.error(f"[{job.id}] Agent exception: {e}")
            await self.queue.mark_failed(job.id, reason=str(e))
            return self._error_result(job.id, f"Browser agent error: {e}")

        status = agent_result.get("status", "error")

        # ── Error ─────────────────────────────────────────────────────────────
        if status == "error":
            reason = agent_result.get("message", "Unknown agent error")
            logger.error(f"[{job.id}] Agent error: {reason}")
            await self.queue.mark_failed(job.id, reason=reason)
            return self._error_result(job.id, reason)

        session_id = agent_result.get("session_id")

        # ── Needs email verification ──────────────────────────────────────────
        if status == "needs_email_verify":
            self._pending_email_verify[job.id] = session_id
            logger.info(
                f"[{job.id}] 📧 Signup done. Waiting for email verification. "
                f"session={session_id}"
            )
            await self._notify({
                **agent_result,
                "job_id":       job.id,
                "title":        job.title,
                "company_name": job.company_name,
                "action":       "verify_email",
            })
            return {
                "job_id":     job.id,
                "status":     "needs_email_verify",
                "session_id": session_id,
                "message":    agent_result.get("message", ""),
            }

        # ── Ready to submit ───────────────────────────────────────────────────
        if status == "ready_to_submit":
            self._pending_confirmations[job.id] = session_id
            logger.info(
                f"[{job.id}] ✅ Form filled. Awaiting user review. "
                f"session={session_id}"
            )
            await self._notify({
                **agent_result,
                "job_id":       job.id,
                "title":        job.title,
                "company_name": job.company_name,
                "action":       "confirm_submit",
            })
            return {
                "job_id":     job.id,
                "status":     "ready_to_submit",
                "session_id": session_id,
                "message":    agent_result.get(
                    "message",
                    f"Form filled for '{job.title}' at {job.company_name}. "
                    "Please review and confirm submission."
                ),
            }

        logger.warning(f"[{job.id}] Unexpected agent status: '{status}'")
        return self._error_result(job.id, f"Unexpected agent status: {status}")

    # ── Stage 2: user confirmed email verification ────────────────────────────

    async def confirm_email_verified(self, job_id: int) -> dict:
        """
        Called when the user has clicked the email verification link.
        Agent resumes in the same session and fills the application form.

        Returns:
          {"job_id": int, "status": "ready_to_submit"|"error", ...}
        """
        session_id = self._pending_email_verify.get(job_id)
        if session_id is None:
            msg = f"No email-verify pending for job [{job_id}]."
            logger.error(msg)
            return self._error_result(job_id, msg)

        logger.info(
            f"[{job_id}] User confirmed email verified. "
            f"Resuming form fill. session={session_id}"
        )

        try:
            result = await self.agent.confirm_email_verified(session_id=session_id)
        except Exception as e:
            logger.error(f"[{job_id}] confirm_email_verified raised: {e}")
            await self.queue.mark_failed(job_id, reason=str(e))
            return self._error_result(job_id, str(e))

        if result.get("status") == "ready_to_submit":
            # Move from email-verify pending → submit pending
            self._pending_email_verify.pop(job_id, None)
            self._pending_confirmations[job_id] = session_id

            logger.info(f"[{job_id}] ✅ Form filled post-verify. Awaiting submit confirmation.")

            await self._notify({
                **result,
                "job_id":       job_id,
                "action":       "confirm_submit",
            })

            return {
                "job_id":     job_id,
                "status":     "ready_to_submit",
                "session_id": session_id,
                "message":    result.get("message", "Form filled. Please review and submit."),
            }

        reason = result.get("message", "Unknown error after email verify")
        await self.queue.mark_failed(job_id, reason=reason)
        return self._error_result(job_id, reason)

    # ── Stage 3: user confirmed — click submit ────────────────────────────────

    async def confirm_submit(self, job_id: int) -> dict:
        """
        Called when the user reviews the filled form and clicks submit.

        Returns:
          {"job_id": int, "status": "submitted"|"error", ...}
        """
        session_id = self._pending_confirmations.get(job_id)
        if session_id is None:
            msg = (
                f"No pending confirmation for job [{job_id}]. "
                "Either not queued, already submitted, or email not yet verified."
            )
            logger.error(msg)
            return self._error_result(job_id, msg)

        logger.info(f"[{job_id}] User confirmed — submitting. session={session_id}")

        try:
            submit_result = await self.agent.confirm_submit(session_id=session_id)
        except Exception as e:
            logger.error(f"[{job_id}] confirm_submit raised: {e}")
            await self.queue.mark_failed(job_id, reason=str(e))
            return self._error_result(job_id, f"Submission failed: {e}")

        if submit_result.get("status") == "submitted":
            await self.queue.mark_applied(job_id)
            self._pending_confirmations.pop(job_id, None)
            logger.info(f"[{job_id}] ✅ Application submitted successfully.")
            return {
                "job_id":     job_id,
                "status":     "submitted",
                "session_id": session_id,
                "message":    f"Application for job [{job_id}] submitted successfully.",
            }

        reason = submit_result.get("message", "Unknown submission error")
        await self.queue.mark_failed(job_id, reason=reason)
        return self._error_result(job_id, reason)

    # ── Batch runner ──────────────────────────────────────────────────────────

    async def run_all(self, max_concurrent: int = 1) -> List[dict]:
        """
        Drain the queue and process every pending job.

        Args:
            max_concurrent: Parallel job limit. Default 1 (sequential).

        Returns:
            List of result dicts from run_single.
        """
        results = []

        if max_concurrent == 1:
            while not self.queue.is_empty():
                job = await self.queue.dequeue()
                if job is None:
                    break
                result = await self.run_single(job)
                results.append(result)
                await asyncio.sleep(2)
        else:
            semaphore = asyncio.Semaphore(max_concurrent)

            async def _guarded(job: Job) -> dict:
                async with semaphore:
                    return await self.run_single(job)

            tasks = []
            while not self.queue.is_empty():
                job = await self.queue.dequeue()
                if job is None:
                    break
                tasks.append(asyncio.create_task(_guarded(job)))

            if tasks:
                results = list(await asyncio.gather(*tasks, return_exceptions=False))

        summary = self.queue.get_summary()
        logger.info(
            f"run_all complete — "
            f"Applied: {summary['applied']}, "
            f"Failed: {summary['failed']}, "
            f"Remaining: {summary['pending']}"
        )
        return results

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _notify(self, payload: dict) -> None:
        """Fire notify_cb if set, swallow errors so they don't break the pipeline."""
        if self.notify_cb:
            try:
                await self.notify_cb(payload)
            except Exception as e:
                logger.warning(f"notify_cb raised (non-fatal): {e}")

    @staticmethod
    def _error_result(job_id: int, message: str) -> dict:
        return {
            "job_id":     job_id,
            "status":     "error",
            "session_id": None,
            "message":    message,
        }

    def get_pending_confirmations(self) -> dict:
        """Jobs waiting for user to click submit."""
        return dict(self._pending_confirmations)

    def get_pending_email_verifications(self) -> dict:
        """Jobs waiting for user to verify email."""
        return dict(self._pending_email_verify)
