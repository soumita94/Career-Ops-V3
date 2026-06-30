"""Service layer for resume upload and retrieval."""

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from career_ops_backend.database.repository import ResumeRepository, UserRepository
from career_ops_backend.storage.resume_storage import StorageService


ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx"}
MAX_RESUME_SIZE = 10 * 1024 * 1024


class ResumeService:
    def __init__(self, db: Session, storage: StorageService) -> None:
        self.db = db
        self.repository = ResumeRepository(db)
        self.user_repository = UserRepository(db)
        self.storage = storage

    async def upload_resume(self, profile_id: int, file: UploadFile):
        self._validate_profile(profile_id)
        await self._validate_file(file)

        existing = self.repository.get_resume(profile_id)
        old_public_url = existing.public_url if existing else None
        storage_key, public_url = await self.storage.upload_resume(file, profile_id)

        resume = self.repository.upload_resume(
            profile_id=profile_id,
            file_name=file.filename or "resume",
            storage_key=storage_key,
            public_url=public_url,
        )

        if old_public_url:
            self.storage.delete_resume(old_public_url)

        return resume

    def get_resume(self, profile_id: int):
        self._validate_profile(profile_id)
        return self.repository.get_resume(profile_id)

    def delete_resume(self, profile_id: int) -> bool:
        self._validate_profile(profile_id)
        resume = self.repository.delete_resume(profile_id)
        if not resume:
            return False
        self.storage.delete_resume(resume.public_url)
        return True

    def _validate_profile(self, profile_id: int) -> None:
        if not self.user_repository.get_profile(profile_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

    async def _validate_file(self, file: UploadFile) -> None:
        filename = file.filename or ""
        suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

        if suffix not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only PDF, DOC, and DOCX resume files are allowed",
            )

        content = await file.read()
        if len(content) > MAX_RESUME_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Resume file must be 10 MB or smaller",
            )
        await file.seek(0)
