import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.job import (
    JobListResponse,
    JobPublicResponse,
    JobSortField,
    SortOrder,
)
from app.services.job_service import get_job_by_id, list_or_search_jobs

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def _parse_skills(skills: list[str] | None) -> list[str] | None:
    if not skills:
        return None
    parsed: list[str] = []
    for entry in skills:
        for part in entry.split(","):
            cleaned = part.strip()
            if cleaned:
                parsed.append(cleaned)
    return parsed or None


def _execute_job_query(
    db: Session,
    q: str | None,
    title: str | None,
    company: str | None,
    location: str | None,
    skills: list[str] | None,
    experience_level: str | None,
    employment_type: str | None,
    limit: int,
    offset: int,
    sort_by: JobSortField,
    sort_order: SortOrder,
) -> JobListResponse:
    return list_or_search_jobs(
        db,
        q=q,
        title=title,
        company=company,
        location=location,
        skills=_parse_skills(skills),
        experience_level=experience_level,
        employment_type=employment_type,
        limit=limit,
        offset=offset,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get(
    "",
    response_model=JobListResponse,
    status_code=status.HTTP_200_OK,
    summary="List discovered jobs",
)
def list_jobs(
    q: str | None = Query(default=None, max_length=200),
    title: str | None = Query(default=None, max_length=200),
    company: str | None = Query(default=None, max_length=200),
    location: str | None = Query(default=None, max_length=200),
    skills: list[str] | None = Query(default=None),
    experience_level: str | None = Query(default=None, max_length=64),
    employment_type: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: JobSortField = Query(default="posted_at"),
    sort_order: SortOrder = Query(default="desc"),
    db: Session = Depends(get_db),
) -> JobListResponse:
    """List jobs with optional filtering, sorting, and pagination."""
    return _execute_job_query(
        db,
        q,
        title,
        company,
        location,
        skills,
        experience_level,
        employment_type,
        limit,
        offset,
        sort_by,
        sort_order,
    )


@router.get(
    "/search",
    response_model=JobListResponse,
    status_code=status.HTTP_200_OK,
    summary="Search discovered jobs",
)
def search_jobs(
    q: str | None = Query(default=None, max_length=200),
    title: str | None = Query(default=None, max_length=200),
    company: str | None = Query(default=None, max_length=200),
    location: str | None = Query(default=None, max_length=200),
    skills: list[str] | None = Query(default=None),
    experience_level: str | None = Query(default=None, max_length=64),
    employment_type: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: JobSortField = Query(default="posted_at"),
    sort_order: SortOrder = Query(default="desc"),
    db: Session = Depends(get_db),
) -> JobListResponse:
    """Search jobs by keyword, title, company, location, skills, and experience."""
    return _execute_job_query(
        db,
        q,
        title,
        company,
        location,
        skills,
        experience_level,
        employment_type,
        limit,
        offset,
        sort_by,
        sort_order,
    )


@router.get(
    "/{job_id}",
    response_model=JobPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Get job details",
)
def get_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> JobPublicResponse:
    """Return a single public job listing by UUID."""
    return get_job_by_id(db=db, job_id=job_id)
