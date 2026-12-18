from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field


class SkillMatchSummary(BaseModel):
    matched_required: list[str] = Field(default_factory=list)
    missing_required: list[str] = Field(default_factory=list)
    matched_preferred: list[str] = Field(default_factory=list)
    missing_preferred: list[str] = Field(default_factory=list)
    required_coverage: float | None = None
    preferred_coverage: float | None = None


class ComponentWeights(BaseModel):
    skill: float
    semantic: float
    keyword: float
    occupation: float = 0.0
    seniority: float = 0.0


class SkillEvidenceItem(BaseModel):
    canonical_name: str
    category: str
    matched_text: str
    requirement_level: Literal["required", "preferred", "mentioned"]
    evidence_source: str
    evidence_snippet: str
    esco_uri: str | None = None


class OccupationSummary(BaseModel):
    role_family: str
    secondary_role_family: str | None = None
    confidence: Literal["high", "medium", "low"]
    confidence_score: float
    is_uncertain: bool
    esco_occupations: list[dict[str, str]] = Field(default_factory=list)
    onet_soc_codes: list[dict[str, str]] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    uncertainty_reason: str | None = None


class SenioritySummary(BaseModel):
    tier: Literal["intern", "entry", "mid", "senior", "lead_staff", "unknown"]
    confidence: Literal["high", "medium", "low"]
    is_uncertain: bool
    years_min: float | None = None
    years_max: float | None = None
    evidence: list[str] = Field(default_factory=list)
    uncertainty_reason: str | None = None


class SignalContribution(BaseModel):
    signal: str
    raw_score: float | None = None
    effective_weight: float
    weighted_points: float | None = None
    status: Literal["active", "unavailable", "uncertain", "degraded"] | str
    note: str


class RelatedSkillNote(BaseModel):
    missing_required: str
    related_in_resume: str
    note: str


class MatchExplanationDetails(BaseModel):
    summary: str
    matched_required_skills: list[str] = Field(default_factory=list)
    matched_preferred_skills: list[str] = Field(default_factory=list)
    missing_important_skills: list[str] = Field(default_factory=list)
    related_resume_skills: list[RelatedSkillNote] = Field(default_factory=list)
    signal_contributions: list[SignalContribution] = Field(default_factory=list)
    uncertainties_and_gaps: list[str] = Field(default_factory=list)


class ScoreBreakdown(BaseModel):
    skill_score: float | None = None
    semantic_score: float | None = None
    keyword_score: float | None = None
    occupation_score: float | None = None
    seniority_score: float | None = None
    active_components: list[str] = Field(default_factory=list)
    effective_weights: ComponentWeights
    default_weights: ComponentWeights


class MatchDataCompleteness(BaseModel):
    has_resume_skills: bool
    has_job_required_skills: bool
    has_job_preferred_skills: bool
    required_skills_source: Literal["structured_field", "description_extracted", "none"]
    has_experience_level: bool
    semantic_used: bool


class MatchedJobSummary(BaseModel):
    id: uuid.UUID
    title: str
    company: str
    location: str
    employment_type: str | None = None
    experience_level: str | None = None
    source_name: str | None = None
    source_url: str | None = None
    posted_at: datetime | None = None
    required_skills: list[str] = Field(default_factory=list)


class MatchItemResponse(BaseModel):
    job: MatchedJobSummary
    overall_score: float | None = None
    score_breakdown: ScoreBreakdown
    skills: SkillMatchSummary
    data_completeness: MatchDataCompleteness
    explanation: list[str] = Field(default_factory=list)
    explanation_details: MatchExplanationDetails | None = None
    job_occupation: OccupationSummary | None = None
    job_seniority: SenioritySummary | None = None


class MatchListResponse(BaseModel):
    resume_id: uuid.UUID
    scoring_version: str
    skill_taxonomy_version: str
    methodology: str
    degraded_mode: bool
    degraded_reason: str | None = None
    semantic_state: str
    keyword_engine: str
    total: int
    limit: int
    offset: int
    items: list[MatchItemResponse] = Field(default_factory=list)


class MatchDetailResponse(BaseModel):
    resume_id: uuid.UUID
    scoring_version: str
    skill_taxonomy_version: str
    methodology: str
    degraded_mode: bool
    degraded_reason: str | None = None
    semantic_state: str
    keyword_engine: str
    resume_skills_detected: list[str] = Field(default_factory=list)
    job_required_skills: list[str] = Field(default_factory=list)
    job_preferred_skills: list[str] = Field(default_factory=list)
    job_mentioned_skills: list[str] = Field(default_factory=list)
    job_skill_evidence: list[SkillEvidenceItem] = Field(default_factory=list)
    resume_occupation: OccupationSummary | None = None
    resume_seniority: SenioritySummary | None = None
    match: MatchItemResponse


class MatchingHealthResponse(BaseModel):
    status: Literal["operational", "degraded"]
    engine_version: str = "jm1"
    available_engine_versions: list[str] = Field(default_factory=lambda: ["jm1", "jm3"])
    scoring_version: str
    skill_taxonomy_version: str
    skill_engine_ready: bool
    keyword_engine: str
    keyword_fallback_reason: str | None = None
    semantic_model_id: str
    semantic_enabled: bool
    semantic_state: str
    semantic_ready: bool
    degraded_mode: bool
    degraded_reason: str | None = None
    cached_job_embeddings: int
    catalog_cache_entries: int = 0
    catalog_cache_hits: int = 0
    catalog_cache_misses: int = 0
    default_weights: ComponentWeights
