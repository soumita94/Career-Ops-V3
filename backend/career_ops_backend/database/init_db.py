"""Database initialization helpers."""

from career_ops_backend.database.base import Base
from career_ops_backend.database.connection import engine


def init_db() -> None:
    from career_ops_backend.database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

