from typing import Literal
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.models.user import User
from app.schemas.matching import (
    MatchDetailResponse,
    MatchingHealthResponse,
    MatchListResponse,
)
from app.services.matching.service import (
    get_matching_health,
    match_resume_to_jobs,
    match_resume_to_single_job,
)

router = APIRouter(tags=["Job Matching"])


@router.get(
    "/matching/health",
    response_model=MatchingHealthResponse,
    summary="Check matching engine health",
    description=(
        "Reports local hybrid matching readiness (skill intelligence, BM25 keyword "
        "engine, and lazy MiniLM semantic state) without loading the model or "
        "exposing user data."
    ),
)
def matching_health(
    engine_version: Literal["jm1", "jm3"] | None = Query(
        default=None,
        description="Optional engine version override ('jm1' or 'jm3'). Defaults to MATCHING_ENGINE_VERSION.",
    ),
    settings: Settings = Depends(get_settings),
) -> MatchingHealthResponse:
    """Return matching engine readiness metadata."""
    return get_matching_health(settings, engine_version=engine_version)


@router.get(
    "/matches",
    response_model=MatchListResponse,
    summary="Match resume against jobs",
    description=(
        "Ranks job opportunities against the authenticated user's completed resume "
        "using deterministic skill intelligence, local MiniLM semantic similarity, "
        "and BM25 keyword relevance."
    ),
    dependencies=[Depends(rate_limit("matching_list", "RATE_LIMIT_MATCHING_PER_MINUTE"))],
)
def list_matches(
    resume_id: uuid.UUID = Query(description="ID of the authenticated user's resume"),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    min_score: float | None = Query(default=None, ge=0.0, le=100.0),
    q: str | None = Query(default=None, max_length=200),
    location: str | None = Query(default=None, max_length=120),
    employment_type: str | None = Query(default=None, max_length=80),
    experience_level: str | None = Query(default=None, max_length=80),
    include_semantic: bool = Query(default=True),
    engine_version: Literal["jm1", "jm3"] | None = Query(
        default=None,
        description="Optional engine version override ('jm1' or 'jm3').",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MatchListResponse:
    """Return ranked hybrid matches for the user's resume."""
    return match_resume_to_jobs(
        db,
        current_user,
        resume_id,
        settings,
        limit=limit,
        offset=offset,
        min_score=min_score,
        q=q,
        location=location,
        employment_type=employment_type,
        experience_level=experience_level,
        include_semantic=include_semantic,
        engine_version=engine_version,
    )


@router.get(
    "/matches/{job_id}",
    response_model=MatchDetailResponse,
    summary="Get single job match detail",
    description=(
        "Returns a detailed hybrid match breakdown, skill comparison, and honest "
        "completeness metadata for one job against the user's completed resume."
    ),
    dependencies=[Depends(rate_limit("matching_detail", "RATE_LIMIT_MATCHING_PER_MINUTE"))],
)
def get_match_detail(
    job_id: uuid.UUID,
    resume_id: uuid.UUID = Query(description="ID of the authenticated user's resume"),
    include_semantic: bool = Query(default=True),
    engine_version: Literal["jm1", "jm3"] | None = Query(
        default=None,
        description="Optional engine version override ('jm1' or 'jm3').",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MatchDetailResponse:
    """Return single-job match analysis for the authenticated user's resume."""
    return match_resume_to_single_job(
        db,
        current_user,
        resume_id,
        job_id,
        settings,
        include_semantic=include_semantic,
        engine_version=engine_version,
    )
