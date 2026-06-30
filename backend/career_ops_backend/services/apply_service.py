"""Service layer for starting and tracking auto-apply tasks."""

from datetime import UTC, datetime

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy.orm import Session

from career_ops_backend.database.repository import (
    ApplicationHistoryRepository,
    JobRepository,
    ResumeRepository,
    UserRepository,
)
from career_ops_backend.services.apply_task_manager import task_manager


class ApplyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.jobs = JobRepository(db)
        self.profiles = UserRepository(db)
        self.resumes = ResumeRepository(db)
        self.history = ApplicationHistoryRepository(db)

    def start_application(self, *, profile_id: int, job_id: int, background_tasks: BackgroundTasks) -> dict:
        profile = self.profiles.get_profile(profile_id)
        if not profile:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

        resume = self.resumes.get_resume(profile_id)
        if not resume:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resume not found")

        job = self.jobs.get_job(job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        if not job.apply_url:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Job apply_url is missing")

        task = task_manager.create_task(job_title=job.title, company=job.company_name)
        self.history.create_application(
            application_id=task["application_id"],
            profile_id=profile_id,
            job=job,
            status="queued",
            started_at=task["started_at"],
        )
        background_tasks.add_task(self._run_application, task["application_id"], profile_id, job_id)
        return {"application_id": task["application_id"], "status": "started"}

    def get_status(self, application_id: str) -> dict | None:
        task = task_manager.get_task(application_id)
        if task:
            return task

        application = self.history.get_application(application_id)
        if not application:
            return None
        return {
            "application_id": application.application_id,
            "status": application.status,
            "job_title": application.job_title,
            "company": application.company_name,
            "started_at": application.started_at,
            "finished_at": application.finished_at,
            "error": application.error,
        }

    def list_profile_applications(self, profile_id: int) -> list[dict]:
        if not self.profiles.get_profile(profile_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
        return [
            {
                "application_id": application.application_id,
                "company_name": application.company_name,
                "job_title": application.job_title,
                "status": application.status,
                "started_at": application.started_at,
                "finished_at": application.finished_at,
            }
            for application in self.history.list_profile_applications(profile_id)
        ]

    def get_application_details(self, application_id: str) -> dict | None:
        application = self.history.get_application(application_id)
        if not application:
            return None
        return {
            "application_id": application.application_id,
            "profile": self._serialize_profile(application.profile),
            "job": self._serialize_job(application.job),
            "status": application.status,
            "error": application.error,
            "started_at": application.started_at,
            "finished_at": application.finished_at,
        }

    async def _run_application(self, application_id: str, profile_id: int, job_id: int) -> None:
        from career_ops_backend.auto_apply.apply_adapter import BrowserUseApplyAdapter
        from career_ops_backend.database.session import SessionLocal

        now = datetime.now(UTC)
        task_manager.mark_running(application_id)
        db = SessionLocal()
        try:
            history = ApplicationHistoryRepository(db)
            history.update_application_status(application_id, status="running", started_at=now)
            profile = UserRepository(db).get_profile(profile_id)
            resume = ResumeRepository(db).get_resume(profile_id)
            job = JobRepository(db).get_job(job_id)
            if not profile or not resume or not job:
                raise RuntimeError("Profile, resume, or job no longer exists")

            result = await BrowserUseApplyAdapter().apply(profile=profile, resume=resume, job=job)
            if result.get("status") == "error":
                raise RuntimeError(result.get("message") or "Browser Use failed")
            if result.get("status") in {"needs_email_verify", "ready_to_submit"}:
                message = result.get("message") or result.get("status") or "Human intervention required"
                final_status = self._classify_error(message)
                task_manager.mark_status(application_id, status=final_status, error=message)
                history.update_application_status(
                    application_id,
                    status=final_status,
                    error=message,
                    finished_at=datetime.now(UTC),
                )
                return

            task_manager.mark_completed(application_id)
            history.update_application_status(
                application_id,
                status="completed",
                error=None,
                finished_at=datetime.now(UTC),
            )
        except Exception as exc:
            error = str(exc)
            final_status = self._classify_error(error)
            task_manager.mark_status(application_id, status=final_status, error=error)
            ApplicationHistoryRepository(db).update_application_status(
                application_id,
                status=final_status,
                error=error,
                finished_at=datetime.now(UTC),
            )
        finally:
            db.close()

    def _classify_error(self, error: str) -> str:
        normalized = error.lower()
        if "captcha" in normalized or "human intervention" in normalized or "verification required" in normalized:
            return "captcha_required"
        return "failed"

    def _serialize_profile(self, profile) -> dict:
        return {
            "id": profile.id,
            "full_name": profile.full_name,
            "email": profile.email,
            "phone": profile.phone,
            "current_title": profile.current_title,
            "linkedin_url": profile.linkedin_url,
            "github_url": profile.github_url,
            "portfolio_url": profile.portfolio_url,
        }

    def _serialize_job(self, job) -> dict:
        return {
            "id": job.id,
            "company_name": job.company_name,
            "title": job.title,
            "location": job.location,
            "apply_url": job.apply_url,
            "company_url": job.company_url,
            "ats": job.ats,
        }
