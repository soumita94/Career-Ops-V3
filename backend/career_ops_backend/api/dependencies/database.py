"""Database dependencies for FastAPI routes."""

from collections.abc import Generator

from sqlalchemy.orm import Session


def get_db() -> Generator[Session, None, None]:
    from career_ops_backend.database.session import SessionLocal

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
