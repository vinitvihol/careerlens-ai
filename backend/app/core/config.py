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


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
