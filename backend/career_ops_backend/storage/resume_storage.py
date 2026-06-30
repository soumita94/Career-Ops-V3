"""Resume storage services."""

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from career_ops_backend.config import settings


class StorageService:
    async def upload_resume(self, file: UploadFile, profile_id: int) -> tuple[str, str]:
        raise NotImplementedError

    def delete_resume(self, url: str) -> None:
        raise NotImplementedError

    def get_public_url(self, storage_key: str) -> str:
        raise NotImplementedError


class HostingerStorageService(StorageService):
    def __init__(self) -> None:
        import boto3

        self.bucket = settings.hostinger_bucket
        self.public_url = settings.hostinger_public_url.rstrip("/")
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.hostinger_endpoint,
            aws_access_key_id=settings.hostinger_access_key,
            aws_secret_access_key=settings.hostinger_secret_key,
        )

    async def upload_resume(self, file: UploadFile, profile_id: int) -> tuple[str, str]:
        storage_key = _build_storage_key(file.filename or "resume", profile_id)
        await file.seek(0)
        self.client.upload_fileobj(
            file.file,
            self.bucket,
            storage_key,
            ExtraArgs={"ContentType": file.content_type or "application/octet-stream"},
        )
        return storage_key, self.get_public_url(storage_key)

    def delete_resume(self, url: str) -> None:
        storage_key = url.removeprefix(f"{self.public_url}/")
        if storage_key:
            self.client.delete_object(Bucket=self.bucket, Key=storage_key)

    def get_public_url(self, storage_key: str) -> str:
        return f"{self.public_url}/{storage_key}"


class LocalStorageService(StorageService):
    def __init__(self) -> None:
        self.storage_dir = Path(__file__).resolve().parent / "resumes"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.public_url = settings.local_storage_public_url.rstrip("/")

    async def upload_resume(self, file: UploadFile, profile_id: int) -> tuple[str, str]:
        storage_key = _build_storage_key(file.filename or "resume", profile_id)
        target = self.storage_dir / storage_key
        target.parent.mkdir(parents=True, exist_ok=True)
        await file.seek(0)
        target.write_bytes(await file.read())
        return storage_key, self.get_public_url(storage_key)

    def delete_resume(self, url: str) -> None:
        storage_key = url.removeprefix(f"{self.public_url}/")
        target = self.storage_dir / storage_key
        if target.exists():
            target.unlink()

    def get_public_url(self, storage_key: str) -> str:
        return f"{self.public_url}/{storage_key}"


def get_storage_service() -> StorageService:
    if all(
        [
            settings.hostinger_endpoint,
            settings.hostinger_access_key,
            settings.hostinger_secret_key,
            settings.hostinger_bucket,
            settings.hostinger_public_url,
        ]
    ):
        return HostingerStorageService()
    return LocalStorageService()


def _build_storage_key(filename: str, profile_id: int) -> str:
    suffix = Path(filename).suffix.lower()
    return f"profile_{profile_id}/{uuid4().hex}{suffix}"

