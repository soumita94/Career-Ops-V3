"""Repository layer for shared PostgreSQL models."""

from collections.abc import Sequence
import logging
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from datetime import datetime, timedelta, timezone
from sqlalchemy import Select, and_, func, or_, select

from career_ops_backend.database.models import ApplicationHistory, Job, Resume, UserProfile


T = TypeVar("T")
logger = logging.getLogger(__name__)


class BaseRepository(Generic[T]):
    def __init__(self, db: Session) -> None:
        self.db = db


class JobRepository(BaseRepository[Job]):
    def create_job(self, job_data: dict[str, Any]) -> Job:
        job = Job(**self._normalize_job_data(job_data))
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        return job

    def bulk_insert_jobs(self, jobs_data: Sequence[dict[str, Any]]) -> dict[str, int]:
        inserted = 0
        updated = 0
        skipped = 0
        errors = 0

        for raw_job in jobs_data:
            try:
                job_data = self._normalize_job_data(raw_job)
                apply_url = job_data.get("apply_url")

                if not apply_url:
                    skipped += 1
                    logger.warning("Skipping job without apply_url: %s", raw_job)
                    continue

                existing = self.db.scalar(select(Job).where(Job.apply_url == apply_url))
                if existing:
                    changed = self._update_existing_job(existing, job_data)
                    if changed:
                        updated += 1
                    else:
                        skipped += 1
                    continue

                self.db.add(Job(**job_data))
                self.db.flush()   # catches DB-level unique violations immediately
                inserted += 1

            except Exception as e:
                self.db.rollback()
                errors += 1
                logger.warning("Skipping one job due to error (%s): %s", e, raw_job)
                # Re-open the session after rollback so remaining jobs still work
                self.db.begin()

        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception("Final commit failed")
            errors += 1

        logger.info(
            "Job batch done. inserted=%s updated=%s skipped=%s errors=%s",
            inserted, updated, skipped, errors,
        )
        return {"inserted": inserted, "updated": updated, "skipped": skipped, "errors": errors}

    def search_jobs(
        self,
        *,
        keyword: str | None = None,
        company_name: str | None = None,
        location: str | None = None,
        location_type: str | None = None,
        ats: str | None = None,
        industry: str | None = None,
        posted_within_hours: int | None = None,
        page: int = 1,
        limit: int = 20,
        sort: str = "newest",
    ) -> tuple[list[Job], int]:
        page = max(page, 1)
        limit = max(min(limit, 100), 1)

        stmt = self._apply_search_filters(
            select(Job),
            keyword=keyword,
            company_name=company_name,
            location=location,
            location_type=location_type,
            ats=ats,
            industry=industry,
            posted_within_hours=posted_within_hours,
        )
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = self._apply_sort(stmt, sort).offset((page - 1) * limit).limit(limit)

        return list(self.db.scalars(stmt).all()), total

    def get_job(self, job_id: int) -> Job | None:
        return self.db.get(Job, job_id)

    def update_job(self, job_id: int, job_data: dict[str, Any]) -> Job | None:
        job = self.get_job(job_id)
        if not job:
            return None

        for key, value in self._normalize_job_data(job_data).items():
            setattr(job, key, value)

        self.db.commit()
        self.db.refresh(job)
        return job

    def delete_job(self, job_id: int) -> bool:
        job = self.get_job(job_id)
        if not job:
            return False

        self.db.delete(job)
        self.db.commit()
        return True

    def _apply_search_filters(
        self,
        stmt: Select[tuple[Job]],
        *,
        keyword: str | None,
        company_name: str | None,
        location: str | None,
        location_type: str | None,
        ats: str | None,
        industry: str | None = None,
        posted_within_hours: int | None = None,
    ) -> Select[tuple[Job]]:
        if keyword:
            pattern = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(
                    Job.title.ilike(pattern),
                    Job.company_name.ilike(pattern),
                    Job.location.ilike(pattern),
                    Job.description.ilike(pattern),
                )
            )

        if company_name:
            stmt = stmt.where(Job.company_name.ilike(f"%{company_name.strip()}%"))
        if location:
            stmt = stmt.where(Job.location.ilike(f"%{location.strip()}%"))
        if location_type:
            # Case-insensitive, ignores hyphens/spaces so "Onsite" matches "on-site"
            normalized = location_type.strip().lower().replace("-", "").replace(" ", "")
            stmt = stmt.where(
                func.lower(func.replace(func.replace(Job.location_type, "-", ""), " ", ""))
                == normalized
            )
        if ats:
            stmt = stmt.where(Job.ats.ilike(f"%{ats.strip()}%"))
        if industry:
            stmt = stmt.where(Job.industry.ilike(f"%{industry.strip()}%"))
        if posted_within_hours:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=posted_within_hours)
            stmt = stmt.where(
                or_(
                    Job.posted_date >= cutoff,
                    and_(Job.posted_date.is_(None), Job.created_at >= cutoff),
                )
            )

        return stmt

    def _apply_sort(self, stmt: Select[tuple[Job]], sort: str) -> Select[tuple[Job]]:
        sort_map = {
            "newest": Job.created_at.desc(),
            "oldest": Job.created_at.asc(),
            "posted_newest": Job.posted_date.desc().nullslast(),
            "posted_oldest": Job.posted_date.asc().nullslast(),
            "title_asc": Job.title.asc().nullslast(),
            "title_desc": Job.title.desc().nullslast(),
            "company_asc": Job.company_name.asc().nullslast(),
            "company_desc": Job.company_name.desc().nullslast(),
        }
        return stmt.order_by(sort_map.get(sort, sort_map["newest"]))

    @staticmethod
    def _normalize_url(url: str | None) -> str | None:
        """Strips trailing slash and lowercases the scheme+host so that
        https://jobs.com/123/ and https://jobs.com/123 are treated as the same job."""
        if not url:
            return None
        url = url.strip().rstrip("/")
        if url.startswith("http://"):
            url = "https://" + url[7:]
        return url

    def _normalize_job_data(self, data: dict[str, Any]) -> dict[str, Any]:
        from career_ops_backend.scraper.services.time_parser import parse_posted_text

        posted_text = data.get("posted_time") or data.get("posted_text")
        parsed_date = data.get("posted_date") or parse_posted_text(posted_text)

        normalized = {
            "company_name": data.get("company_name"),
            "title": data.get("title") or data.get("Job_title"),
            "location": data.get("location"),
            "location_type": data.get("location_type"),
            "apply_url": self._normalize_url(
                data.get("apply_url") or data.get("url") or data.get("job_url")
            ),
            "company_url": data.get("company_url"),
            "description": data.get("description"),
            "salary": data.get("salary"),
            "employment_type": data.get("employment_type"),
            "experience_level": data.get("experience_level"),
            "ats": data.get("ats") or data.get("ATS"),
            "industry": data.get("industry"),
            "posted_text": posted_text,
            "posted_date": parsed_date,
        }
        return {key: value for key, value in normalized.items() if value is not None}

    def _update_existing_job(self, job: Job, job_data: dict[str, Any]) -> bool:
        changed = False

        for key, value in job_data.items():
            if key == "apply_url":
                continue
            if getattr(job, key) != value:
                setattr(job, key, value)
                changed = True

        return changed


class UserRepository(BaseRepository[UserProfile]):
    def create_profile(self, profile_data: dict[str, Any]) -> UserProfile:
        profile = UserProfile(**profile_data)
        self.db.add(profile)
        self.db.commit()
        self.db.refresh(profile)
        return profile

    def get_profile(self, profile_id: int) -> UserProfile | None:
        return self.db.get(UserProfile, profile_id)

    def update_profile(self, profile_id: int, profile_data: dict[str, Any]) -> UserProfile | None:
        profile = self.get_profile(profile_id)
        if not profile:
            return None

        for key, value in profile_data.items():
            setattr(profile, key, value)

        self.db.commit()
        self.db.refresh(profile)
        return profile

    def delete_profile(self, profile_id: int) -> bool:
        profile = self.get_profile(profile_id)
        if not profile:
            return False

        self.db.delete(profile)
        self.db.commit()
        return True


class ResumeRepository(BaseRepository[Resume]):
    def upload_resume(
        self,
        *,
        profile_id: int,
        file_name: str,
        storage_key: str,
        public_url: str,
    ) -> Resume:
        resume = self.get_resume(profile_id)

        if resume:
            resume.file_name = file_name
            resume.storage_key = storage_key
            resume.public_url = public_url
        else:
            resume = Resume(
                profile_id=profile_id,
                file_name=file_name,
                storage_key=storage_key,
                public_url=public_url,
            )
            self.db.add(resume)

        self.db.commit()
        self.db.refresh(resume)
        return resume

    def get_resume(self, profile_id: int) -> Resume | None:
        return self.db.scalar(select(Resume).where(Resume.profile_id == profile_id))

    def delete_resume(self, profile_id: int) -> Resume | None:
        resume = self.get_resume(profile_id)
        if not resume:
            return None

        self.db.delete(resume)
        self.db.commit()
        return resume


class ApplicationHistoryRepository(BaseRepository[ApplicationHistory]):
    def create_application(
        self,
        *,
        application_id: str,
        profile_id: int,
        job: Job,
        status: str = "queued",
        started_at=None,
    ) -> ApplicationHistory:
        application = ApplicationHistory(
            application_id=application_id,
            profile_id=profile_id,
            job_id=job.id,
            company_name=job.company_name,
            job_title=job.title,
            apply_url=job.apply_url,
            status=status,
            started_at=started_at,
        )
        self.db.add(application)
        self.db.commit()
        self.db.refresh(application)
        return application

    def update_application_status(
        self,
        application_id: str,
        *,
        status: str,
        error: str | None = None,
        started_at=None,
        finished_at=None,
    ) -> ApplicationHistory | None:
        application = self.get_application(application_id)
        if not application:
            return None

        application.status = status
        application.error = error
        if started_at is not None:
            application.started_at = started_at
        if finished_at is not None:
            application.finished_at = finished_at

        self.db.commit()
        self.db.refresh(application)
        return application

    def get_application(self, application_id: str) -> ApplicationHistory | None:
        return self.db.scalar(
            select(ApplicationHistory).where(ApplicationHistory.application_id == application_id)
        )

    def list_profile_applications(self, profile_id: int) -> list[ApplicationHistory]:
        return list(
            self.db.scalars(
                select(ApplicationHistory)
                .where(ApplicationHistory.profile_id == profile_id)
                .order_by(ApplicationHistory.created_at.desc())
            ).all()
        )
