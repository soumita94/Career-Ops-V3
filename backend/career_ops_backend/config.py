"""Central configuration for the Career-Ops backend."""

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PACKAGE_DIR = Path(__file__).resolve().parent
AUTO_APPLY_DIR = PACKAGE_DIR / "auto_apply"
SCRAPER_DIR = PACKAGE_DIR / "scraper"

load_dotenv(PACKAGE_DIR.parent / ".env")
load_dotenv(AUTO_APPLY_DIR / ".env")
load_dotenv(SCRAPER_DIR / ".env")


class Settings(BaseSettings):
    app_name: str = "Career-Ops Backend"
    environment: str = "development"
    debug: bool = Field(default=False, validation_alias="APP_DEBUG")

    database_url: str = ""

    browser_use_api_key: str = ""
    frontend_origin: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    chroma_collection_name: str = "user_profile"
    embedding_model: str = "openai/text-embedding-3-small"
    rag_top_k: int = 3

    status_pending: int = 0
    status_applied: int = 1
    status_failed: int = -1

    browser_use_api_url: str = "https://api.browser-use.com/api/v3"
    browser_use_poll_interval: float = 5.0
    browser_use_task_timeout: float = 600.0
    browser_use_model: str = "glm-5.2"

    resume_use_gdrive: bool = False
    resume_use_s3: bool = False
    gdrive_resume_url: str = ""
    s3_resume_url: str = ""

    hostinger_endpoint: str = ""
    hostinger_access_key: str = ""
    hostinger_secret_key: str = ""
    hostinger_bucket: str = ""
    hostinger_public_url: str = ""
    local_storage_public_url: str = "http://127.0.0.1:8000/storage/resumes"

    model_config = SettingsConfigDict(
        env_file=(
            str(PACKAGE_DIR.parent / ".env"),
            str(AUTO_APPLY_DIR / ".env"),
            str(SCRAPER_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

BROWSER_USE_API_KEY: str = settings.browser_use_api_key
ANTHROPIC_API_KEY: str = settings.anthropic_api_key
OPENAI_API_KEY: str = settings.openai_api_key

BASE_DIR: Path = AUTO_APPLY_DIR
RAG_DIR: Path = AUTO_APPLY_DIR / "rag"
DOCUMENTS_DIR: Path = RAG_DIR / "documents"
USER_DATA_MD: Path = RAG_DIR / "user_data.md"
CHROMA_STORE_DIR: Path = RAG_DIR / "chroma_store"

JOB_DB_PATH: Path = AUTO_APPLY_DIR / "database" / "career_ops.db"
DATABASE_URL: str = settings.database_url

CHROMA_COLLECTION_NAME: str = settings.chroma_collection_name
EMBEDDING_MODEL: str = settings.embedding_model
RAG_TOP_K: int = settings.rag_top_k

STATUS_PENDING: int = settings.status_pending
STATUS_APPLIED: int = settings.status_applied
STATUS_FAILED: int = settings.status_failed

BROWSER_USE_API_URL: str = settings.browser_use_api_url
BROWSER_USE_POLL_INTERVAL: float = settings.browser_use_poll_interval
BROWSER_USE_TASK_TIMEOUT: float = settings.browser_use_task_timeout

RESUME_USE_GDRIVE: bool = settings.resume_use_gdrive
RESUME_USE_S3: bool = settings.resume_use_s3
GDRIVE_RESUME_URL: str = settings.gdrive_resume_url
S3_RESUME_URL: str = settings.s3_resume_url

HOSTINGER_ENDPOINT: str = settings.hostinger_endpoint
HOSTINGER_ACCESS_KEY: str = settings.hostinger_access_key
HOSTINGER_SECRET_KEY: str = settings.hostinger_secret_key
HOSTINGER_BUCKET: str = settings.hostinger_bucket
HOSTINGER_PUBLIC_URL: str = settings.hostinger_public_url
LOCAL_STORAGE_PUBLIC_URL: str = settings.local_storage_public_url


def get_resume_url() -> str:
    if RESUME_USE_GDRIVE and RESUME_USE_S3:
        import logging

        logging.getLogger(__name__).warning(
            "Both RESUME_USE_GDRIVE and RESUME_USE_S3 are True. "
            "Google Drive takes priority. Set the other to false."
        )

    if RESUME_USE_GDRIVE:
        return GDRIVE_RESUME_URL

    if RESUME_USE_S3:
        return S3_RESUME_URL

    return ""


def get_resume_provider_name() -> str:
    if RESUME_USE_GDRIVE:
        return "Google Drive"
    if RESUME_USE_S3:
        return "AWS S3"
    return "None (resume upload will be skipped)"


def validate_config() -> None:
    missing = []

    if not BROWSER_USE_API_KEY:
        missing.append("BROWSER_USE_API_KEY")
    if not OPENAI_API_KEY:
        missing.append("OPENAI_API_KEY")
    if RESUME_USE_GDRIVE and not GDRIVE_RESUME_URL:
        missing.append("GDRIVE_RESUME_URL (you set RESUME_USE_GDRIVE=true but left the URL empty)")
    if RESUME_USE_S3 and not S3_RESUME_URL:
        missing.append("S3_RESUME_URL (you set RESUME_USE_S3=true but left the URL empty)")
    if not DATABASE_URL:
        missing.append("DATABASE_URL")

    if missing:
        raise EnvironmentError(
            "Missing required environment variables:\n"
            + "\n".join(f"  - {name}" for name in missing)
            + "\nCopy .env.example to .env and fill in the values."
        )
