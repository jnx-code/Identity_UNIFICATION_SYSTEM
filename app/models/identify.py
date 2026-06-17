"""Identity identification request/response models."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class IdentifyRequest(BaseModel):
    """Incoming identity payload from any channel."""

    name: str = Field(..., min_length=1, max_length=200, description="Display name")
    email: Optional[str] = Field(default="", description="Email address")
    phone: Optional[str] = Field(default="", description="Phone number")
    instagram: Optional[str] = Field(default="", description="Instagram handle")
    source: str = Field(..., min_length=1, max_length=50, description="Source channel")

    @field_validator("email", "phone", "instagram", "name", "source")
    @classmethod
    def strip_value(cls, value: str) -> str:
        return value.strip() if value else ""


class MatchMethod(BaseModel):
    """Breakdown of individual matching signals."""

    email_match: bool = False
    phone_match: bool = False
    name_similarity: float = Field(default=0.0, ge=0, le=100)
    instagram_similarity: float = Field(default=0.0, ge=0, le=100)


class MatchDecision(str, Enum):
    """Outcome of the identity resolution process."""

    AUTO_LINK = "auto_link"
    MANUAL_REVIEW = "manual_review"
    CREATE_NEW = "create_new"


class IdentifyResponse(BaseModel):
    """Identity resolution result."""

    matched: bool
    author_id: Optional[str] = None
    confidence: float = Field(..., ge=0, le=100)
    decision: MatchDecision
    method: MatchMethod
    message: Optional[str] = None
