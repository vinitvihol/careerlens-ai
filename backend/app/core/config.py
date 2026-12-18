from functools import lru_cache
from pathlib import Path
from typing import Annotated,Any

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Resolve repository root (.env lives at repo root if present)
ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application settings loaded from environment variables or root .env file."""

    PROJECT_NAME: str = "CareerLens AI API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    API_PREFIX: str = "/api"
    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
    DATABASE_URL: str | None = None
    JWT_SECRET_KEY: SecretStr | None = None
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    RESUME_UPLOAD_DIR: str = str(ROOT_DIR / "data" / "uploads")
    MAX_RESUME_FILE_SIZE_BYTES: int = 5 * 1024 * 1024
    MAX_RESUME_PDF_PAGES: int = 30
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 15
    RATE_LIMIT_REGISTER_PER_MINUTE: int = 30
    RATE_LIMIT_UPLOAD_PER_MINUTE: int = 20
    RATE_LIMIT_MATCHING_PER_MINUTE: int = 60
    MATCHING_SEMANTIC_ENABLED: bool = True
    MATCHING_EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    MATCHING_LOCAL_FILES_ONLY: bool = False
    MATCHING_JOB_CACHE_MAX_SIZE: int = 2000
    MATCHING_SEMANTIC_RETRY_COOLDOWN_SECONDS: int = 300
    MATCHING_ENGINE_VERSION: str = "jm1"

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Accept either a comma-separated string or a list of origins."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return value
        raise ValueError("CORS_ORIGINS must be a list or comma-separated string.")

    @field_validator("JWT_ALGORITHM")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        """Restrict JWT signing to HS256."""
        if value != "HS256":
            raise ValueError("JWT_ALGORITHM must be HS256.")
        return value

    @field_validator("JWT_ACCESS_TOKEN_EXPIRE_MINUTES")
    @classmethod
    def validate_jwt_expiry(cls, value: int) -> int:
        """Ensure token expiration minutes is positive."""
        if value <= 0:
            raise ValueError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be positive.")
        return value

    @field_validator("MAX_RESUME_FILE_SIZE_BYTES")
    @classmethod
    def validate_max_resume_size(cls, value: int) -> int:
        """Ensure max upload file size limit is positive."""
        if value <= 0:
            raise ValueError("MAX_RESUME_FILE_SIZE_BYTES must be positive.")
        return value

    @field_validator(
        "MAX_RESUME_PDF_PAGES",
        "RATE_LIMIT_WINDOW_SECONDS",
        "RATE_LIMIT_LOGIN_PER_MINUTE",
        "RATE_LIMIT_REGISTER_PER_MINUTE",
        "RATE_LIMIT_UPLOAD_PER_MINUTE",
        "RATE_LIMIT_MATCHING_PER_MINUTE",
    )
    @classmethod
    def validate_positive_security_limits(cls, value: int) -> int:
        """Ensure PDF page caps and rate-limit quotas are strictly positive."""
        if value <= 0:
            raise ValueError("Security quota and page limit settings must be positive.")
        return value

    @field_validator("MATCHING_JOB_CACHE_MAX_SIZE")
    @classmethod
    def validate_matching_cache_size(cls, value: int) -> int:
        """Ensure cached job embedding capacity is positive."""
        if value <= 0:
            raise ValueError("MATCHING_JOB_CACHE_MAX_SIZE must be positive.")
        return value

    @field_validator("MATCHING_SEMANTIC_RETRY_COOLDOWN_SECONDS")
    @classmethod
    def validate_semantic_retry_cooldown(cls, value: int) -> int:
        """Ensure semantic retry cooldown is non-negative."""
        if value < 0:
            raise ValueError("MATCHING_SEMANTIC_RETRY_COOLDOWN_SECONDS must be non-negative.")
        return value

    @field_validator("MATCHING_ENGINE_VERSION")
    @classmethod
    def validate_matching_engine_version(cls, value: str) -> str:
        """Restrict matching engine version to supported jm1 or jm3 identifiers."""
        normalized = (value or "").strip().lower()
        if normalized not in {"jm1", "jm3"}:
            raise ValueError("MATCHING_ENGINE_VERSION must be 'jm1' or 'jm3'.")
        return normalized


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
