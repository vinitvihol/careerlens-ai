from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field


class ResumeAnalysisData(BaseModel):
    """Structured career information extracted from a resume."""

    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    professional_summary: str | None = None
    education: list[str] = Field(default_factory=list)
    work_experience: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)


class ResumeSummaryResponse(BaseModel):
    """Resume metadata response excluding internal filesystem paths."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    file_size_bytes: int
    mime_type: str
    processing_status: str
    page_count: int | None = None
    error_message: str | None = None
    uploaded_at: datetime
    created_at: datetime
    updated_at: datetime


class ResumeDetailResponse(ResumeSummaryResponse):
    """Full resume details including extracted text and structured analysis."""

    extracted_text: str | None = None
    structured_analysis: ResumeAnalysisData | None = None


class ResumeListResponse(BaseModel):
    """Paginated/listed resumes owned by the authenticated user."""

    items: list[ResumeSummaryResponse]
    total: int


class ResumeAnalysisResponse(BaseModel):
    """Structured resume analysis endpoint response."""

    resume_id: uuid.UUID
    original_filename: str
    processing_status: str
    page_count: int | None = None
    error_message: str | None = None
    analysis: ResumeAnalysisData | None = None
