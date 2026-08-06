"""
browser_agent/agent.py

Browser Use Cloud SDK v3 — handles three-stage human-in-the-loop flow:

  Stage 1: apply()
    → Create session → run fill+submit task
    → If login wall with email verify: agent signs up, outputs NEEDS_EMAIL_VERIFY
      → return "needs_email_verify"
    → If no email verify needed: agent fills form, uploads resume, submits
      → return "submitted"

  Stage 2 (only if email verify needed): confirm_email_verified()
    → Run follow-up task in same session: navigate to job, fill, upload, submit
    → Return "submitted"

  confirm_submit() is now a FALLBACK only — used if auto-submit somehow fails.
  Under normal flow the agent submits on its own.

The session stays alive across all stages via session_id.
"""

import asyncio
import logging

from career_ops_backend.config import settings

from browser_use_sdk.v3 import AsyncBrowserUse

from career_ops_backend.config import (
    BROWSER_USE_API_KEY,
    BROWSER_USE_TASK_TIMEOUT,
)
from career_ops_backend.auto_apply.database.schema import Job
from career_ops_backend.auto_apply.browser_agent.prompt_builder import (
    build_apply_prompt,
    build_resume_apply_prompt,
    build_confirm_prompt,
    READY_SIGNAL,
    SIGNUP_SIGNAL,
    SUBMITTED_SIGNAL,
)

logger = logging.getLogger(__name__)


class JobApplicationAgent:
    """
    Wraps Browser Use SDK v3.

    State tracked per job_id:
      _active_sessions : job_id → session_id
      _session_jobs    : session_id → Job  (for follow-up prompts)
    """

    def __init__(self) -> None:
        self._client = AsyncBrowserUse(api_key=BROWSER_USE_API_KEY)
        self._active_sessions: dict[int, str] = {}
        self._session_jobs:    dict[str, Job]  = {}

    # ── Stage 1: fill + auto-submit ───────────────────────────────────────────

    async def apply(
        self,
        job: Job,
        user_profile: str,
        user_context: str,
    ) -> dict:
        """
        Create a browser session, run the apply prompt which fills the form,
        uploads the resume, and submits automatically.

        Returns one of:
          {"status": "submitted",          "session_id": ..., "live_url": ..., "message": ...}
          {"status": "needs_email_verify", "session_id": ..., "live_url": ..., "message": ...}
          {"status": "error",              "message": ...}
        """
        task_prompt = build_apply_prompt(job, user_profile, user_context)

        logger.info(
            f"[{job.id}] Creating Browser Use session for '{job.title}' @ {job.company_name}"
        )

        # ── Create persistent session ─────────────────────────────────────────
        try:
            session    = await self._client.sessions.create()
            session_id = session.id
            live_url   = session.live_url
            self._active_sessions[job.id] = session_id
            self._session_jobs[session_id] = job
            logger.info(f"[{job.id}] Session: {session_id} | Live: {live_url}")
        except Exception as e:
            logger.error(f"[{job.id}] Session create failed: {e}")
            return self._error(job.id, f"Failed to create browser session: {e}")

        # ── Run the apply+submit task ─────────────────────────────────────────
        output = await self._run_task(job.id, session_id, task_prompt)

        if output is None:
            await self._stop_session(session_id)
            return self._error(job.id, "Browser task timed out or crashed.")

        # ── Interpret output signal ───────────────────────────────────────────

        # Best case — agent auto-submitted successfully
        if SUBMITTED_SIGNAL in output:
            logger.info(f"[{job.id}] ✅ Application submitted automatically.")
            await self._stop_session(session_id)
            self._active_sessions.pop(job.id, None)
            self._session_jobs.pop(session_id, None)
            return {
                "status":     "submitted",
                "session_id": session_id,
                "live_url":   live_url,
                "job_id":     job.id,
                "message":    output,
            }

        # Agent hit an email verification wall — stop and wait for user
        if SIGNUP_SIGNAL in output:
            logger.info(
                f"[{job.id}] 📧 Account created — email verification needed. "
                f"Session kept alive: {session_id}"
            )
            return {
                "status":     "needs_email_verify",
                "session_id": session_id,
                "live_url":   live_url,
                "job_id":     job.id,
                "message":    output,
            }

        # Agent filled form but did not auto-submit (rare — maybe submit btn not found)
        # Fall back to old READY_TO_SUBMIT behaviour
        if READY_SIGNAL in output:
            logger.warning(
                f"[{job.id}] Agent returned READY_TO_SUBMIT instead of auto-submitting. "
                "Will attempt fallback submit."
            )
            fallback = await self._fallback_submit(job, session_id, live_url)
            return fallback

        # Agent reported a hard error
        if output.startswith("ERROR:"):
            logger.error(f"[{job.id}] Agent error: {output}")
            await self._stop_session(session_id)
            return self._error(job.id, output)

        # Unrecognised output
        logger.warning(f"[{job.id}] No recognised signal. Output:\n{output[:400]}")
        await self._stop_session(session_id)
        return self._error(
            job.id,
            f"Task finished without a recognised signal. Output: {output[:300]}"
        )

    # ── Stage 2: after user confirms email is verified ────────────────────────

    async def confirm_email_verified(self, session_id: str) -> dict:
        """
        Called after the user clicks the email verification link.
        Runs a follow-up task in the SAME session:
          - Navigate to job URL
          - Fill the full application form
          - Upload resume
          - Auto-submit

        Returns:
          {"status": "submitted" | "error", ...}
        """
        job = self._session_jobs.get(session_id)
        if not job:
            return {
                "status":  "error",
                "message": f"No job found for session {session_id}. "
                           "Session may have expired.",
            }

        logger.info(
            f"Email verified for session {session_id}. "
            f"Resuming application for '{job.title}' @ {job.company_name}."
        )

        prompt = build_resume_apply_prompt(job)
        output = await self._run_task(job.id, session_id, prompt)

        if output is None:
            await self._stop_session(session_id)
            return self._error(job.id, "Post-verify task timed out or crashed.")

        if SUBMITTED_SIGNAL in output:
            logger.info(f"[{job.id}] ✅ Application submitted after email verify.")
            await self._stop_session(session_id)
            self._active_sessions.pop(job.id, None)
            self._session_jobs.pop(session_id, None)
            live_url = await self._get_live_url(session_id)
            return {
                "status":     "submitted",
                "session_id": session_id,
                "live_url":   live_url,
                "job_id":     job.id,
                "message":    output,
            }

        # Fallback if agent didn't auto-submit
        if READY_SIGNAL in output:
            live_url = await self._get_live_url(session_id)
            return await self._fallback_submit(job, session_id, live_url)

        if output.startswith("ERROR:"):
            await self._stop_session(session_id)
            return self._error(job.id, output)

        await self._stop_session(session_id)
        return self._error(
            job.id,
            f"Post-verify task finished without SUBMITTED signal. Output: {output[:300]}"
        )

    # ── Fallback submit (if agent stopped at READY_TO_SUBMIT) ─────────────────

    async def _fallback_submit(self, job: Job, session_id: str, live_url: str) -> dict:
        """
        If the agent stopped at READY_TO_SUBMIT instead of auto-submitting,
        send a follow-up task to click the submit button.
        """
        logger.info(f"[{job.id}] Running fallback submit in session {session_id}.")
        prompt = build_confirm_prompt(job)
        output = await self._run_task(job.id, session_id, prompt, timeout=120.0)

        await self._stop_session(session_id)
        self._active_sessions.pop(job.id, None)
        self._session_jobs.pop(session_id, None)

        if output and SUBMITTED_SIGNAL in output:
            logger.info(f"[{job.id}] ✅ Fallback submit succeeded.")
            return {
                "status":     "submitted",
                "session_id": session_id,
                "live_url":   live_url,
                "job_id":     job.id,
                "message":    output,
            }

        return self._error(
            job.id,
            f"Fallback submit did not confirm submission. Output: {(output or '')[:300]}"
        )

    # ── Internal helpers ──────────────────────────────────────────────────────

    async def _run_task(
        self,
        job_id: int,
        session_id: str,
        prompt: str,
        timeout: float = None,
    ) -> str | None:
        """Run a task in a session, return output string or None on timeout/error."""
        if timeout is None:
            timeout = BROWSER_USE_TASK_TIMEOUT
        try:
            result = await asyncio.wait_for(
                self._client.run(
                    prompt,
                    session_id=session_id,
                    llm_model=settings.browser_use_model,
                ),
                timeout=timeout,
            )
            return result.output or ""
        except asyncio.TimeoutError:
            logger.error(f"[{job_id}] Task timed out after {timeout}s.")
            return None
        except Exception as e:
            logger.error(f"[{job_id}] Task error: {e}")
            return None

    async def _stop_session(self, session_id: str) -> None:
        try:
            await self._client.sessions.stop(session_id)
            logger.info(f"Session {session_id} stopped.")
        except Exception as e:
            logger.warning(f"Could not stop session {session_id}: {e}")

    async def _get_live_url(self, session_id: str) -> str:
        try:
            session = await self._client.sessions.get(session_id)
            return session.live_url or ""
        except Exception:
            return ""

    @staticmethod
    def _error(job_id: int, message: str) -> dict:
        return {
            "status":     "error",
            "session_id": None,
            "live_url":   None,
            "job_id":     job_id,
            "message":    message,
        }

    # ── Utility ───────────────────────────────────────────────────────────────

    async def cancel_job(self, job_id: int) -> bool:
        session_id = self._active_sessions.pop(job_id, None)
        if not session_id:
            return False
        self._session_jobs.pop(session_id, None)
        await self._stop_session(session_id)
        logger.info(f"Job [{job_id}] cancelled.")
        return True

    def get_active_tasks(self) -> dict:
        return dict(self._active_sessions)
