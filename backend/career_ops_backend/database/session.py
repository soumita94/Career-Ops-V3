"""SQLAlchemy session factory."""

from sqlalchemy.orm import sessionmaker

from career_ops_backend.database.connection import engine


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)

