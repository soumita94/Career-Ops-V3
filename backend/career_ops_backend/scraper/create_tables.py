from career_ops_backend.scraper.database.db import engine
from career_ops_backend.scraper.database.model import Base

Base.metadata.create_all(
    bind=engine
)

print(
    "Database created successfully"
)
