"""Service layer for user profiles."""

from sqlalchemy.orm import Session

from career_ops_backend.database.models import UserProfile
from career_ops_backend.database.repository import UserRepository


class ProfileService:
    def __init__(self, db: Session) -> None:
        self.repository = UserRepository(db)

    def create_profile(self, profile_data: dict) -> UserProfile:
        return self.repository.create_profile(self._normalize_profile_data(profile_data))

    def get_profile(self, profile_id: int) -> UserProfile | None:
        return self.repository.get_profile(profile_id)

    def update_profile(self, profile_id: int, profile_data: dict) -> UserProfile | None:
        return self.repository.update_profile(profile_id, self._normalize_profile_data(profile_data))

    def delete_profile(self, profile_id: int) -> bool:
        return self.repository.delete_profile(profile_id)

    def _normalize_profile_data(self, profile_data: dict) -> dict:
        url_fields = {"linkedin_url", "github_url", "portfolio_url"}
        return {
            key: str(value) if key in url_fields and value is not None else value
            for key, value in profile_data.items()
        }
