from datetime import datetime
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

JobSortField = Literal["posted_at", "created_at", "title", "company"]
SortOrder = Literal["asc", "desc"]


class JobPublicResponse(BaseModel):
    """Public job opportunity response excluding internal deduplication keys."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    company: str
    location: str | None = None
    description: str
    required_skills: list[str] = Field(default_factory=list)
    source_url: str | None = None
    source_name: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    posted_at: datetime | None = None
    job_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    """Paginated list of discovered jobs."""

    items: list[JobPublicResponse]
    total: int
    limit: int
    offset: int


class JobIngestRecord(BaseModel):
    """Validated schema for ingesting external or structured dataset job records."""

    title: str = Field(min_length=1, max_length=255)
    company: str = Field(min_length=1, max_length=255)
    location: str | None = Field(default=None, max_length=255)
    description: str = Field(min_length=1)
    required_skills: list[str] = Field(default_factory=list)
    source_url: str | None = Field(default=None, max_length=1024)
    source_name: str = Field(min_length=1, max_length=120)
    external_id: str | None = Field(default=None, max_length=255)
    employment_type: str | None = Field(default=None, max_length=64)
    experience_level: str | None = Field(default=None, max_length=64)
    posted_at: datetime | None = None
    job_metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title", "company", "description", "source_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise ValueError("source_url must start with http:// or https://.")
        return cleaned

    @field_validator("required_skills")
    @classmethod
    def normalize_skills(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for skill in value:
            cleaned = skill.strip()
            key = cleaned.lower()
            if cleaned and key not in seen:
                seen.add(key)
                result.append(cleaned)
        return result


class JobIngestResult(BaseModel):
    """Summary metrics for a job ingestion batch."""

    source_name: str
    total_received: int
    inserted: int
    skipped_duplicates: int
    failed: int


class JobProvenance(BaseModel):
    """Verified provenance and licensing metadata retained per ingested job."""

    source: str = Field(min_length=1, max_length=120)
    external_id: str | None = Field(default=None, max_length=255)
    source_url: str | None = Field(default=None, max_length=1024)
    collected_at: str = Field(min_length=1, max_length=64)
    license: str = Field(min_length=1, max_length=255)
    commercial_use_permitted: bool
    attribution_required: bool
    attribution_text: str = Field(min_length=1, max_length=255)
    redistribution_notes: str = Field(min_length=1, max_length=512)
    country: str = Field(min_length=1, max_length=120)
    job_category: str = Field(min_length=1, max_length=120)
    data_origin: Literal["real", "synthetic", "augmented"] = "real"
    processing_version: str = "jm3-stage1-v1"
