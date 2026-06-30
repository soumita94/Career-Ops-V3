"""Pydantic schemas for user profiles."""

from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field, HttpUrl


class ProfileBase(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=50)
    date_of_birth: date | None = None
    current_title: str | None = None
    years_of_experience: int | None = Field(default=None, ge=0)
    linkedin_url: HttpUrl | None = None
    github_url: HttpUrl | None = None
    portfolio_url: HttpUrl | None = None
    country: str | None = None
    state: str | None = None
    city: str | None = None
    address: str | None = None
    postal_code: str | None = None
    citizenship: str | None = None
    visa_status: str | None = None
    sponsorship_required: bool | None = None
    highest_degree: str | None = None
    university: str | None = None
    graduation_year: int | None = Field(default=None, ge=1900, le=2100)
    preferred_job_title: str | None = None
    preferred_location: str | None = None
    expected_salary: str | None = None
    notice_period: str | None = None
    willing_to_relocate: bool | None = None
    willing_to_travel: bool | None = None


class ProfileCreate(ProfileBase):
    full_name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=50)


class ProfileUpdate(ProfileBase):
    pass


class ProfileResponse(ProfileCreate):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

