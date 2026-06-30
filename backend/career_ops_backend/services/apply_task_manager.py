"""In-memory task manager for auto-apply jobs."""

from datetime import UTC, datetime
from threading import Lock
from uuid import uuid4


class ApplyTaskManager:
    def __init__(self) -> None:
        self._tasks: dict[str, dict] = {}
        self._lock = Lock()

    def create_task(self, *, job_title: str | None, company: str | None) -> dict:
        application_id = uuid4().hex
        task = {
            "application_id": application_id,
            "status": "queued",
            "job_title": job_title,
            "company": company,
            "started_at": datetime.now(UTC),
            "finished_at": None,
            "error": None,
        }
        with self._lock:
            self._tasks[application_id] = task
        return task

    def get_task(self, application_id: str) -> dict | None:
        with self._lock:
            task = self._tasks.get(application_id)
            return dict(task) if task else None

    def mark_running(self, application_id: str) -> None:
        self._update(application_id, status="running")

    def mark_completed(self, application_id: str) -> None:
        self._update(application_id, status="completed", finished_at=datetime.now(UTC), error=None)

    def mark_failed(self, application_id: str, error: str) -> None:
        self._update(application_id, status="failed", finished_at=datetime.now(UTC), error=error)

    def mark_status(self, application_id: str, *, status: str, error: str | None = None) -> None:
        self._update(application_id, status=status, finished_at=datetime.now(UTC), error=error)

    def _update(self, application_id: str, **changes) -> None:
        with self._lock:
            if application_id in self._tasks:
                self._tasks[application_id].update(changes)


task_manager = ApplyTaskManager()
