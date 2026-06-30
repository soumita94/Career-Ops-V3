"""add industry and posted_text columns

Revision ID: 0002_add_industry_posted
Revises: 
Create Date: 2026-06-30
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_add_industry_posted"
down_revision = None  # set this to your previous revision id if you have one
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("industry", sa.String(length=100), nullable=True))
    op.add_column("jobs", sa.Column("posted_text", sa.String(length=100), nullable=True))
    op.create_index("ix_jobs_industry", "jobs", ["industry"])


def downgrade() -> None:
    op.drop_index("ix_jobs_industry", table_name="jobs")
    op.drop_column("jobs", "posted_text")
    op.drop_column("jobs", "industry")