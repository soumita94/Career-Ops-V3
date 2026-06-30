"""Shared SQLAlchemy engine configuration."""

from sqlalchemy import Engine, create_engine

from career_ops_backend.config import settings


def _normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return database_url


def create_database_engine() -> Engine:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is required to configure the PostgreSQL engine.")

    return create_engine(
        _normalize_database_url(settings.database_url),
        pool_pre_ping=True,
        future=True,
    )


engine = create_database_engine()

