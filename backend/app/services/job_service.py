import logging
import uuid

from fastapi import HTTPException, status
from sqlalchemy import Text, cast, exists, func, literal_column, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.job import Job
from app.schemas.job import (
    JobListResponse,
    JobPublicResponse,
    JobSortField,
    SortOrder,
)

logger = logging.getLogger(__name__)


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcards so user input is matched literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_or_search_jobs(
    db: Session,
    *,
    q: str | None = None,
    title: str | None = None,
    company: str | None = None,
    location: str | None = None,
    skills: list[str] | None = None,
    experience_level: str | None = None,
    employment_type: str | None = None,
    limit: int = 20,
    offset: int = 0,
    sort_by: JobSortField = "posted_at",
    sort_order: SortOrder = "desc",
) -> JobListResponse:
    """Filter, sort, and paginate public job listings safely."""
    stmt = select(Job)

    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(
            or_(
                Job.title.ilike(pattern, escape="\\"),
                Job.company.ilike(pattern, escape="\\"),
                Job.location.ilike(pattern, escape="\\"),
                Job.description.ilike(pattern, escape="\\"),
                cast(Job.required_skills, Text).ilike(pattern, escape="\\"),
            )
        )

    if title and title.strip():
        stmt = stmt.where(Job.title.ilike(f"%{_escape_like(title.strip())}%", escape="\\"))

    if company and company.strip():
        stmt = stmt.where(
            Job.company.ilike(f"%{_escape_like(company.strip())}%", escape="\\")
        )

    if location and location.strip():
        stmt = stmt.where(
            Job.location.ilike(f"%{_escape_like(location.strip())}%", escape="\\")
        )

    if experience_level and experience_level.strip():
        stmt = stmt.where(
            func.lower(Job.experience_level) == experience_level.strip().lower()
        )

    if employment_type and employment_type.strip():
        stmt = stmt.where(
            func.lower(Job.employment_type) == employment_type.strip().lower()
        )

    if skills:
        for skill in skills:
            cleaned = skill.strip()
            if not cleaned:
                continue
            skill_elem = func.jsonb_array_elements_text(Job.required_skills).alias(
                "skill_item"
            )
            stmt = stmt.where(
                exists(
                    select(1)
                    .select_from(skill_elem)
                    .where(func.lower(literal_column("skill_item")) == cleaned.lower())
                )
            )

    sort_column_map = {
        "posted_at": Job.posted_at,
        "created_at": Job.created_at,
        "title": Job.title,
        "company": Job.company,
    }
    sort_col = sort_column_map[sort_by]
    order_expr = sort_col.asc() if sort_order == "asc" else sort_col.desc()
    if sort_by == "posted_at":
        order_expr = order_expr.nulls_last()

    try:
        total_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(db.scalar(total_stmt) or 0)

        items_stmt = (
            stmt.order_by(order_expr, Job.created_at.desc(), Job.id.asc())
            .limit(limit)
            .offset(offset)
        )
        jobs = list(db.scalars(items_stmt))
    except SQLAlchemyError as exc:
        logger.warning("Job discovery query failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve jobs.",
        ) from exc

    return JobListResponse(
        items=[JobPublicResponse.model_validate(job) for job in jobs],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_job_by_id(db: Session, job_id: uuid.UUID) -> JobPublicResponse:
    """Return a single public job listing by UUID or raise 404."""
    try:
        job = db.get(Job, job_id)
    except SQLAlchemyError as exc:
        logger.warning("Job lookup failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve job.",
        ) from exc

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )

    return JobPublicResponse.model_validate(job)
