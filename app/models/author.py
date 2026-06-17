"""Author-related Pydantic models."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class AuthorBase(BaseModel):
    """Shared author fields."""

    full_name: str = Field(..., min_length=1, max_length=200, description="Full display name")
    email: Optional[str] = Field(default=None, description="Email address")
    phone: Optional[str] = Field(default=None, description="Phone number with country code")
    instagram: Optional[str] = Field(default=None, description="Instagram handle")
    source: str = Field(..., min_length=1, max_length=50, description="Origin channel")
    verified: bool = Field(default=False, description="Whether identity is verified")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: Optional[str]) -> Optional[str]:
        if value is None or value.strip() == "":
            return None
        return value.strip().lower()

    @field_validator("phone", "instagram", "source")
    @classmethod
    def strip_strings(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @field_validator("instagram")
    @classmethod
    def normalize_instagram(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        handle = value.lstrip("@").lower()
        return handle if handle else None


class AuthorCreate(AuthorBase):
    """Request model for creating a new author."""

    confidence_score: Optional[float] = Field(default=None, ge=0, le=100)


class AuthorUpdate(BaseModel):
    """Partial update model for authors."""

    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    email: Optional[str] = None
    phone: Optional[str] = None
    instagram: Optional[str] = None
    source: Optional[str] = None
    confidence_score: Optional[float] = Field(default=None, ge=0, le=100)
    verified: Optional[bool] = None


class AuthorResponse(BaseModel):
    """Author record returned by the API."""

    author_id: str
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    instagram: Optional[str] = None
    source: str
    confidence_score: Optional[float] = None
    verified: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    airtable_record_id: Optional[str] = Field(
        default=None,
        description="Internal Airtable record ID",
        exclude=True,
    )

    model_config = {"from_attributes": True}
