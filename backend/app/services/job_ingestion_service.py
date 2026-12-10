import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import httpx2
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.job import Job
from app.schemas.job import JobIngestRecord, JobIngestResult

logger = logging.getLogger(__name__)


def compute_job_dedup_key(record: JobIngestRecord) -> str:
    """Compute a deterministic SHA-256 deduplication key from normalized job identity fields."""
    parts = [
        record.title.strip().lower(),
        record.company.strip().lower(),
        (record.location or "").strip().lower(),
        (record.source_url or "").strip().lower(),
    ]
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ingest_job_records(
    db: Session,
    raw_records: list[dict[str, Any]],
    default_source_name: str = "structured_dataset",
) -> JobIngestResult:
    """
    Validate and ingest a batch of job records into PostgreSQL.

    Malformed records and duplicates are skipped safely without corrupting existing data.
    """
    inserted = 0
    skipped_duplicates = 0
    failed = 0

    for raw in raw_records:
        if not isinstance(raw, dict):
            failed += 1
            continue

        candidate = dict(raw)
        candidate.setdefault("source_name", default_source_name)

        try:
            record = JobIngestRecord.model_validate(candidate)
        except ValidationError:
            failed += 1
            continue

        dedup_key = compute_job_dedup_key(record)

        # Check existing duplicates by (source_name, external_id) or dedup_key
        existing_id = None
        if record.external_id:
            existing_id = db.scalar(
                select(Job.id).where(
                    Job.source_name == record.source_name,
                    Job.external_id == record.external_id,
                )
            )
        if existing_id is None:
            existing_id = db.scalar(select(Job.id).where(Job.dedup_key == dedup_key))

        if existing_id is not None:
            skipped_duplicates += 1
            continue

        job = Job(
            title=record.title,
            company=record.company,
            location=record.location,
            description=record.description,
            required_skills=record.required_skills,
            source_url=record.source_url,
            source_name=record.source_name,
            external_id=record.external_id,
            dedup_key=dedup_key,
            employment_type=record.employment_type,
            experience_level=record.experience_level,
            posted_at=record.posted_at,
            job_metadata=record.job_metadata,
        )

        try:
            with db.begin_nested():
                db.add(job)
                db.flush()
            inserted += 1
        except IntegrityError:
            skipped_duplicates += 1
        except SQLAlchemyError as exc:
            logger.warning("Job ingestion DB error: %s", type(exc).__name__)
            failed += 1

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Job ingestion commit failed: %s", type(exc).__name__)
        raise RuntimeError("Failed to commit ingested jobs.") from exc

    return JobIngestResult(
        source_name=default_source_name,
        total_received=len(raw_records),
        inserted=inserted,
        skipped_duplicates=skipped_duplicates,
        failed=failed,
    )


def ingest_from_json_file(
    db: Session,
    dataset_path: Path,
    default_source_name: str = "structured_dataset",
) -> JobIngestResult:
    """Load and ingest a structured JSON array of job records from disk."""
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("Job dataset JSON must be a list of job objects.")
    return ingest_job_records(db, payload, default_source_name=default_source_name)


def fetch_remotive_jobs(limit: int = 25, timeout_seconds: float = 10.0) -> list[dict[str, Any]]:
    """
    Fetch public remote job listings from Remotive's official public API.

    Maps fields to JobIngestRecord-compatible dicts without fabricating URLs or data.
    """
    response = httpx2.get(
        "https://remotive.com/api/remote-jobs",
        params={"limit": max(1, min(limit, 100))},
        timeout=timeout_seconds,
    )
    response.raise_for_status()
    data = response.json()
    raw_jobs = data.get("jobs", []) if isinstance(data, dict) else []

    normalized: list[dict[str, Any]] = []
    for item in raw_jobs:
        if not isinstance(item, dict):
            continue
        tags = item.get("tags") or []
        skills = [str(t).strip() for t in tags if str(t).strip()]
        normalized.append(
            {
                "title": item.get("title"),
                "company": item.get("company_name"),
                "location": item.get("candidate_required_location"),
                "description": item.get("description"),
                "required_skills": skills,
                "source_url": item.get("url"),
                "source_name": "remotive",
                "external_id": str(item["id"]) if item.get("id") is not None else None,
                "employment_type": item.get("job_type"),
                "posted_at": item.get("publication_date"),
                "job_metadata": {
                    "category": item.get("category"),
                    "salary": item.get("salary"),
                },
            }
        )
    return normalized
