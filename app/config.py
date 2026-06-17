"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the identity unification service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "AI User Identity Unification System"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Airtable
    airtable_api_key: str = Field(default="", description="Airtable personal access token")
    airtable_base_id: str = Field(default="", description="Airtable base ID")
    airtable_authors_table: str = Field(default="Authors", description="Authors table name")
    airtable_manual_review_table: str = Field(
        default="Manual Review",
        description="Manual review queue table name",
    )

    # Google Gemini
    gemini_api_key: str = Field(default="", description="Google Gemini API key")
    gemini_model: str = Field(default="gemini-2.0-flash", description="Gemini model name")
    gemini_timeout: float = Field(default=30.0, description="Gemini request timeout in seconds")
    gemini_max_retries: int = Field(default=3, description="Max retry attempts for Gemini calls")

    # Matching thresholds
    auto_link_threshold: float = Field(default=85.0, description="Auto-link confidence threshold")
    manual_review_threshold: float = Field(default=60.0, description="Manual review lower bound")

    # Matching weights (must sum to 1.0)
    weight_email: float = 0.4
    weight_phone: float = 0.3
    weight_name: float = 0.2
    weight_instagram: float = 0.1


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
