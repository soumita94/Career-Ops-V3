from career_ops_backend.database.repository import JobRepository
from career_ops_backend.database.session import SessionLocal


def search_jobs(keyword):
    db = SessionLocal()
    try:
        repository = JobRepository(db)
        jobs, _ = repository.search_jobs(keyword=keyword, limit=100)
        return jobs
    finally:
        db.close()

