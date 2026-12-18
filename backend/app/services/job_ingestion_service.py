from datetime import datetime, timedelta, timezone
import hashlib
from html import unescape
import json
import logging
from pathlib import Path
import re
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

import httpx2
from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.job import Job
from app.schemas.job import JobIngestRecord, JobIngestResult, JobProvenance

logger = logging.getLogger(__name__)

JM3_PROCESSING_VERSION = "jm3-stage1-v1"
_USER_AGENT = "CareerLensAI-Ingestion/1.0"

SOURCE_LICENSE_POLICY: dict[str, dict[str, Any]] = {
    "jobicy": {
        "license": "Jobicy Public API v2 Fair-Use Terms (commercial apps permitted)",
        "commercial_use_permitted": True,
        "attribution_required": True,
        "attribution_text": "Job listing sourced via Jobicy (https://jobicy.com)",
        "redistribution_notes": (
            "Preserve original Jobicy URL and visible Jobicy attribution; "
            "poll at most once per hour."
        ),
    },
    "himalayas": {
        "license": "Himalayas Remote Jobs API Terms (commercial apps permitted)",
        "commercial_use_permitted": True,
        "attribution_required": True,
        "attribution_text": "Job listing sourced via Himalayas (https://himalayas.app)",
        "redistribution_notes": (
            "Keep applicationLink unchanged for Apply actions and credit Himalayas; "
            "do not forward to third-party boards or Google/LinkedIn Jobs."
        ),
    },
    "remotive": {
        "license": "Remotive Public API Terms (source linkback required)",
        "commercial_use_permitted": True,
        "attribution_required": True,
        "attribution_text": "Job listing sourced via Remotive (https://remotive.com)",
        "redistribution_notes": (
            "Link back to canonical Remotive URL and credit Remotive; "
            "max 4 polls/day, <=2 req/min; no forwarding to major job boards."
        ),
    },
}

_NON_TECH_EXCLUSIONS_RE = re.compile(
    r"\b(?:physician|nurse|medical|therapist|psychologist|veterinary|pharmacist|"
    r"accountant|bookkeeper|auditor|tax|cpa|fan chat|adult|onlyfans|"
    r"cold caller|appointment setter|sales representative|account executive|"
    r"inside sales|sales contractor|business development|telemarketer|"
    r"customer service|customer support|patient care|recruiter|talent acquisition|"
    r"hr generalist|human resources|paralegal|legal counsel|"
    r"copywriter|freelance writer|content writer|ad rater|transcription|rater|social media|"
    r"truck driver|warehouse|delivery driver|chef|housekeeper|teacher|tutor|"
    r"graphic designer|video editor|animator)\b",
    re.IGNORECASE,
)

_TECH_INCLUDE_RE = re.compile(
    r"\b(?:software|developer|engineer|engineering|backend|front[\s-]?end|"
    r"full[\s-]?stack|python|java|javascript|typescript|react|node\.?js|golang|"
    r"rust|c\+\+|c#|\.net|data\s+scientist|data\s+engineer|data\s+analyst|"
    r"analytics\s+engineer|machine\s+learning|ml\s+engineer|ai\s+engineer|"
    r"applied\s+scientist|deep\s+learning|nlp|computer\s+vision|llm|devops|"
    r"sre|site\s+reliability|platform\s+engineer|cloud\s+engineer|cloud\s+architect|"
    r"kubernetes|terraform|aws|azure|gcp|security\s+engineer|qa\s+engineer|"
    r"sdet|database\s+administrator|mlops)\b",
    re.IGNORECASE,
)

_TECH_INDUSTRY_RE = re.compile(
    r"\b(?:developer|software|engineering|data[\s-]science|data[\s-]analytics|"
    r"data\s+and\s+analytics|devops|cloud|sysadmin|it|information\s+technology|"
    r"machine\s+learning|ai)\b",
    re.IGNORECASE,
)

_EUROPE_MARKERS = (
    "europe",
    "emea",
    "germany",
    "united kingdom",
    "uk",
    "france",
    "spain",
    "italy",
    "netherlands",
    "poland",
    "sweden",
    "switzerland",
    "ireland",
    "portugal",
    "austria",
    "belgium",
    "denmark",
    "finland",
    "norway",
)


_RETRYABLE_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504})


def _retry_delay_seconds(
    attempt: int,
    backoff_seconds: float,
    retry_after_header: str | None = None,
) -> float:
    if retry_after_header:
        try:
            parsed = float(retry_after_header.strip())
            if parsed > 0:
                return min(parsed, 10.0)
        except ValueError:
            pass
    return max(0.0, backoff_seconds * (2**attempt))


def _fetch_json_url(
    url: str,
    params: dict[str, Any] | None = None,
    timeout_seconds: float = 15.0,
    *,
    max_retries: int = 3,
    backoff_seconds: float = 1.0,
) -> dict[str, Any]:
    """Fetch JSON over HTTPS with short retry/backoff on 429/5xx/timeouts and urllib ConnectError fallback."""
    full_url = url
    if params:
        clean_params = {k: v for k, v in params.items() if v is not None}
        if clean_params:
            full_url = f"{url}?{urllib.parse.urlencode(clean_params)}"

    attempts = max(1, max_retries)
    for attempt in range(attempts):
        try:
            response = httpx2.get(
                full_url,
                headers={"User-Agent": _USER_AGENT, "Accept": "application/json"},
                timeout=timeout_seconds,
                follow_redirects=True,
            )
            if response.status_code in _RETRYABLE_HTTP_STATUSES:
                if attempt < attempts - 1:
                    delay = _retry_delay_seconds(
                        attempt,
                        backoff_seconds,
                        response.headers.get("Retry-After") if response.headers else None,
                    )
                    logger.warning(
                        "Retryable HTTP %s from %s (attempt %d/%d); sleeping %.2fs",
                        response.status_code,
                        url,
                        attempt + 1,
                        attempts,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                response.raise_for_status()
            response.raise_for_status()
            data = response.json()
            return data if isinstance(data, dict) else {}
        except (httpx2.TimeoutException, TimeoutError) as exc:
            if attempt < attempts - 1:
                delay = _retry_delay_seconds(attempt, backoff_seconds)
                logger.warning(
                    "Timeout fetching %s (%s, attempt %d/%d); sleeping %.2fs",
                    url,
                    type(exc).__name__,
                    attempt + 1,
                    attempts,
                    delay,
                )
                time.sleep(delay)
                continue
            raise
        except httpx2.ConnectError:
            try:
                req = urllib.request.Request(
                    full_url,
                    headers={"User-Agent": _USER_AGENT, "Accept": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except urllib.error.HTTPError as err:
                if err.code in _RETRYABLE_HTTP_STATUSES and attempt < attempts - 1:
                    retry_after = err.headers.get("Retry-After") if err.headers else None
                    delay = _retry_delay_seconds(attempt, backoff_seconds, retry_after)
                    logger.warning(
                        "Retryable urllib HTTP %s from %s (attempt %d/%d); sleeping %.2fs",
                        err.code,
                        url,
                        attempt + 1,
                        attempts,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                raise
            except (urllib.error.URLError, TimeoutError) as err:
                if attempt < attempts - 1:
                    delay = _retry_delay_seconds(attempt, backoff_seconds)
                    logger.warning(
                        "Network fallback error fetching %s (%s, attempt %d/%d); sleeping %.2fs",
                        url,
                        type(err).__name__,
                        attempt + 1,
                        attempts,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                raise

    return {}


def classify_country_region(
    raw_location: str | None,
    location_restrictions: list[str] | None = None,
) -> str:
    """Classify geographic coverage honestly without fabricating country metadata."""
    tokens: list[str] = []
    if location_restrictions:
        tokens.extend(str(loc).strip() for loc in location_restrictions if str(loc).strip())
    if raw_location and raw_location.strip():
        tokens.append(raw_location.strip())

    joined = " | ".join(tokens).lower()
    if not joined:
        if location_restrictions is not None and len(location_restrictions) == 0:
            return "Worldwide / Remote"
        return "Unspecified"

    if "india" in joined:
        return "India"
    if any(w in joined for w in ("worldwide", "anywhere", "global", "remote - global")):
        return "Worldwide / Remote"
    if "apac" in joined or "asia" in joined:
        return "APAC (incl. India-eligible)"
    if any(w in joined for w in ("usa", "united states", "u.s.", "north america", "americas")):
        return "United States / Americas"
    if any(w in joined for w in _EUROPE_MARKERS):
        return "Europe / EMEA"
    return "Other"


def format_location_string(
    raw_location: str | None = None,
    location_restrictions: list[str] | None = None,
) -> str | None:
    """Build a bounded <=255 char human-readable location string from provider metadata."""
    if location_restrictions is not None:
        cleaned = [str(x).strip() for x in location_restrictions if str(x).strip()]
        if not cleaned:
            return "Worldwide"
        if len(cleaned) <= 4:
            joined = ", ".join(cleaned)
            return joined[:255]
        if "India" in cleaned:
            others = [c for c in cleaned if c != "India"][:2]
            summary = f"India, {', '.join(others)} (+{len(cleaned) - 1 - len(others)} regions)"
            return summary[:255]
        summary = f"{', '.join(cleaned[:3])} (+{len(cleaned) - 3} regions)"
        return summary[:255]

    if raw_location and raw_location.strip():
        return unescape(raw_location.strip())[:255]
    return None


def classify_tech_category(
    title: str,
    categories: list[str] | None = None,
    description: str = "",
) -> str:
    """Categorize a job into CareerLens AI's target tech domains or Non-Tech."""
    title_l = title.lower()
    cats_l = " ".join(str(c).lower() for c in (categories or []))

    # Explicit non-tech role exclusion unless title clearly names an engineering/data role
    if _NON_TECH_EXCLUSIONS_RE.search(title_l) and not _TECH_INCLUDE_RE.search(title_l):
        return "Non-Tech"

    if any(
        kw in title_l or kw in cats_l
        for kw in (
            "devops",
            "sre",
            "site reliability",
            "kubernetes",
            "infrastructure",
            "platform engineer",
            "cloud infrastructure",
        )
    ):
        return "DevOps"

    if any(
        kw in title_l or kw in cats_l
        for kw in ("cloud engineer", "cloud architect", "aws ", "azure ", "gcp ")
    ):
        return "Cloud Computing"

    if any(
        kw in title_l or kw in cats_l
        for kw in (
            "machine learning",
            "ai engineer",
            "ai/ml",
            "applied scientist",
            "nlp",
            "deep learning",
            "computer vision",
            "llm",
            "generative ai",
            "mlops",
        )
    ):
        return "AI & Machine Learning"

    if any(
        kw in title_l or kw in cats_l
        for kw in ("data scientist", "data-science", "data science", "research scientist")
    ):
        return "Data Science"

    if any(
        kw in title_l or kw in cats_l
        for kw in (
            "data analyst",
            "business intelligence",
            "bi analyst",
            "analytics engineer",
            "data engineer",
            "data-analytics",
            "data and analytics",
        )
    ):
        return "Data Analytics"

    if any(
        kw in title_l or kw in cats_l
        for kw in (
            "software",
            "developer",
            "backend",
            "back-end",
            "back end",
            "frontend",
            "front-end",
            "front end",
            "full-stack",
            "fullstack",
            "full stack",
            "qa engineer",
            "sdet",
            "security engineer",
            "mobile engineer",
            "ios",
            "android",
            "systems engineer",
            "web engineer",
            "python",
            "java ",
            "golang",
        )
    ):
        return "Software Engineering"

    if _TECH_INDUSTRY_RE.search(cats_l) and _TECH_INCLUDE_RE.search(
        f"{title} {description[:600]}"
    ):
        return "Software Engineering"

    return "Non-Tech"


def normalize_employment_type(raw_type: str | list[str] | None) -> str | None:
    """Normalize provider employment types cleanly without inventing values."""
    if not raw_type:
        return None
    token = raw_type[0] if isinstance(raw_type, list) else raw_type
    if not isinstance(token, str) or not token.strip():
        return None
    norm = re.sub(r"[\s-]+", "_", token.strip().lower())
    mapping = {
        "full_time": "full_time",
        "fulltime": "full_time",
        "part_time": "part_time",
        "parttime": "part_time",
        "contract": "contract",
        "contractor": "contract",
        "freelance": "freelance",
        "internship": "internship",
        "intern": "internship",
    }
    return mapping.get(norm, norm[:64])


def normalize_experience_level(raw_level: str | list[str] | None) -> str | None:
    """Normalize explicit provider seniority fields; return None when unstated."""
    if not raw_level:
        return None
    joined = (
        " ".join(str(x) for x in raw_level)
        if isinstance(raw_level, list)
        else str(raw_level)
    ).strip().lower()
    if not joined:
        return None
    if "entry" in joined or "intern" in joined or "graduate" in joined or "fresher" in joined:
        return "Entry"
    if "junior" in joined or "jr" in joined:
        return "Junior"
    if "mid" in joined or "intermediate" in joined:
        return "Mid"
    if "senior" in joined or "sr" in joined:
        return "Senior"
    if any(k in joined for k in ("lead", "staff", "principal", "director", "head", "architect")):
        return "Lead"
    return None


def _build_provenance(
    *,
    source_name: str,
    external_id: str | None,
    source_url: str | None,
    country: str,
    job_category: str,
    collected_at: str,
) -> dict[str, Any]:
    policy = SOURCE_LICENSE_POLICY.get(
        source_name,
        {
            "license": "Verified Public Source",
            "commercial_use_permitted": True,
            "attribution_required": True,
            "attribution_text": f"Job listing sourced via {source_name}",
            "redistribution_notes": "Retain canonical attribution and source link.",
        },
    )
    provenance = JobProvenance(
        source=source_name,
        external_id=external_id,
        source_url=source_url,
        collected_at=collected_at,
        license=policy["license"],
        commercial_use_permitted=policy["commercial_use_permitted"],
        attribution_required=policy["attribution_required"],
        attribution_text=policy["attribution_text"],
        redistribution_notes=policy["redistribution_notes"],
        country=country,
        job_category=job_category,
        data_origin="real",
        processing_version=JM3_PROCESSING_VERSION,
    )
    return provenance.model_dump()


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

        # Check existing duplicates by (source_name, external_id), dedup_key, or normalized (title, company, location)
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


def normalize_remotive_item_with_reason(
    item: dict[str, Any],
    *,
    tech_only: bool = True,
    collected_at: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """
    Map one raw Remotive job payload to a validated dict with full provenance.

    Returns (record, rejection_reason) matching Jobicy and Himalayas adapters.
    """
    if not isinstance(item, dict):
        return None, "malformed"
    title = unescape(str(item.get("title") or "")).strip()
    company = unescape(str(item.get("company_name") or "")).strip()
    description = str(item.get("description") or "").strip()
    if not title or not company or not description:
        return None, "missing_required_fields"

    location = format_location_string(raw_location=item.get("candidate_required_location"))
    tags = item.get("tags") or []
    skills = [str(t).strip() for t in tags if str(t).strip()]
    raw_cat = item.get("category")
    tech_cat = classify_tech_category(
        title,
        categories=[str(raw_cat)] if raw_cat else [],
        description=description,
    )
    if tech_only and tech_cat == "Non-Tech":
        return None, "non_tech"

    country = classify_country_region(location)
    external_id = str(item["id"]) if item.get("id") is not None else None
    source_url = item.get("url")
    collected = collected_at or datetime.now(timezone.utc).isoformat()

    return (
        {
            "title": title[:255],
            "company": company[:255],
            "location": location,
            "description": description,
            "required_skills": skills,
            "source_url": source_url,
            "source_name": "remotive",
            "external_id": external_id,
            "employment_type": normalize_employment_type(item.get("job_type")),
            "experience_level": None,  # Remotive does not expose an explicit seniority field
            "posted_at": item.get("publication_date"),
            "job_metadata": {
                "category": raw_cat,
                "salary": item.get("salary"),
                "provenance": _build_provenance(
                    source_name="remotive",
                    external_id=external_id,
                    source_url=source_url,
                    country=country,
                    job_category=tech_cat,
                    collected_at=collected,
                ),
            },
        },
        None,
    )


def normalize_remotive_item(
    item: dict[str, Any],
    *,
    tech_only: bool = False,
    collected_at: str | None = None,
) -> dict[str, Any] | None:
    """Map one raw Remotive job payload to a validated dict with full provenance."""
    record, _reason = normalize_remotive_item_with_reason(
        item, tech_only=tech_only, collected_at=collected_at
    )
    return record


def fetch_remotive_jobs_with_stats(
    limit: int = 25,
    category: str | None = None,
    *,
    tech_only: bool = True,
    timeout_seconds: float = 15.0,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Fetch public remote job listings from Remotive's official public API with consistent
    tech-domain filtering and per-record reconciliation stats matching Jobicy & Himalayas.
    """
    params: dict[str, Any] = {"limit": max(1, min(limit, 100))}
    if category and category.strip():
        params["category"] = category.strip()

    try:
        data = _fetch_json_url(
            "https://remotive.com/api/remote-jobs",
            params=params,
            timeout_seconds=timeout_seconds,
        )
    except Exception:
        # Preserve httpx2.get signature compatibility for existing unit test mocks
        response = httpx2.get(
            "https://remotive.com/api/remote-jobs",
            params=params,
            timeout=timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()

    raw_jobs = data.get("jobs", []) if isinstance(data, dict) else []
    collected = datetime.now(timezone.utc).isoformat()
    seen_ids: set[str] = set()
    normalized: list[dict[str, Any]] = []
    stats: dict[str, Any] = {
        "source": "remotive",
        "category": category.strip() if category and category.strip() else None,
        "raw_fetched": len(raw_jobs),
        "within_batch_duplicates": 0,
        "rejected_non_tech": 0,
        "rejected_malformed": 0,
        "truncated_by_target_limit": 0,
        "accepted": 0,
    }

    for item in raw_jobs:
        ext_id = (
            str(item.get("id"))
            if isinstance(item, dict) and item.get("id") is not None
            else None
        )
        if ext_id and ext_id in seen_ids:
            stats["within_batch_duplicates"] += 1
            continue
        record, reason = normalize_remotive_item_with_reason(
            item, tech_only=tech_only, collected_at=collected
        )
        if reason == "non_tech":
            stats["rejected_non_tech"] += 1
            continue
        if reason is not None or record is None:
            stats["rejected_malformed"] += 1
            continue
        if ext_id:
            seen_ids.add(ext_id)
        normalized.append(record)

    stats["accepted"] = len(normalized)
    return normalized, stats


def fetch_remotive_jobs(
    limit: int = 25,
    category: str | None = None,
    timeout_seconds: float = 15.0,
    *,
    tech_only: bool = False,
) -> list[dict[str, Any]]:
    """
    Fetch public remote job listings from Remotive's official public API.

    Maps fields to JobIngestRecord-compatible dicts without fabricating URLs or data.
    """
    records, _stats = fetch_remotive_jobs_with_stats(
        limit=limit,
        category=category,
        tech_only=tech_only,
        timeout_seconds=timeout_seconds,
    )
    return records


def normalize_jobicy_item(
    item: dict[str, Any],
    *,
    tech_only: bool = True,
    collected_at: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """
    Map one raw Jobicy v2 API object into a JobIngestRecord-compatible dict.
    Returns (record, rejection_reason).
    """
    if not isinstance(item, dict):
        return None, "malformed"

    title = unescape(str(item.get("jobTitle") or "")).strip()
    company = unescape(str(item.get("companyName") or "")).strip()
    description = str(item.get("jobDescription") or "").strip()
    source_url = item.get("url")
    if not title or not company or not description or not source_url:
        return None, "missing_required_fields"

    industries = [
        unescape(str(ind)).strip()
        for ind in (item.get("jobIndustry") or [])
        if str(ind).strip()
    ]
    tech_category = classify_tech_category(
        title, categories=industries, description=description
    )
    if tech_only and tech_category == "Non-Tech":
        return None, "non_tech"

    raw_geo = item.get("jobGeo")
    location = format_location_string(raw_location=str(raw_geo) if raw_geo else None)
    country = classify_country_region(location)
    external_id = str(item["id"]) if item.get("id") is not None else None
    collected = collected_at or datetime.now(timezone.utc).isoformat()

    exp_level = normalize_experience_level(
        item.get("jobLevel") or item.get("jobLevelSlugs")
    )
    emp_type = normalize_employment_type(
        item.get("jobTypeSlugs") or item.get("jobType")
    )

    return (
        {
            "title": title[:255],
            "company": company[:255],
            "location": location,
            "description": description,
            "required_skills": [],  # Jobicy v2 omits explicit skill arrays; never fabricated
            "source_url": str(source_url).strip(),
            "source_name": "jobicy",
            "external_id": external_id,
            "employment_type": emp_type,
            "experience_level": exp_level,
            "posted_at": item.get("pubDate"),
            "job_metadata": {
                "industries": industries,
                "raw_level": item.get("jobLevel"),
                "expiry_date": item.get("expiryDate"),
                "provenance": _build_provenance(
                    source_name="jobicy",
                    external_id=external_id,
                    source_url=str(source_url).strip(),
                    country=country,
                    job_category=tech_category,
                    collected_at=collected,
                ),
            },
        },
        None,
    )


def fetch_jobicy_jobs(
    *,
    queries: list[dict[str, Any]] | None = None,
    tech_only: bool = True,
    timeout_seconds: float = 15.0,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Fetch real jobs from Jobicy's official public API v2 across targeted queries.
    Deduplicates across overlapping query responses by external_id before returning.
    """
    default_queries = queries or [
        {"count": 50, "geo": "india"},
        {"count": 50, "industry": "dev"},
        {"count": 50, "industry": "data-science"},
        {"count": 50, "industry": "engineering"},
    ]

    collected = datetime.now(timezone.utc).isoformat()
    seen_ids: set[str] = set()
    records: list[dict[str, Any]] = []
    stats = {
        "source": "jobicy",
        "raw_fetched": 0,
        "within_batch_duplicates": 0,
        "rejected_non_tech": 0,
        "rejected_malformed": 0,
        "truncated_by_target_limit": 0,
        "accepted": 0,
    }

    for idx, params in enumerate(default_queries):
        data = _fetch_json_url(
            "https://jobicy.com/api/v2/remote-jobs",
            params=params,
            timeout_seconds=timeout_seconds,
        )
        raw_jobs = data.get("jobs", []) if isinstance(data, dict) else []
        stats["raw_fetched"] += len(raw_jobs)

        for item in raw_jobs:
            ext_id = str(item.get("id")) if isinstance(item, dict) and item.get("id") is not None else None
            if ext_id and ext_id in seen_ids:
                stats["within_batch_duplicates"] += 1
                continue
            record, reason = normalize_jobicy_item(
                item, tech_only=tech_only, collected_at=collected
            )
            if reason == "non_tech":
                stats["rejected_non_tech"] += 1
                continue
            if reason is not None or record is None:
                stats["rejected_malformed"] += 1
                continue
            if ext_id:
                seen_ids.add(ext_id)
            records.append(record)

        if idx < len(default_queries) - 1:
            time.sleep(0.35)

    stats["accepted"] = len(records)
    return records, stats


def _parse_epoch_or_iso(raw_val: Any) -> str | None:
    if isinstance(raw_val, (int, float)) and raw_val > 0:
        return datetime.fromtimestamp(float(raw_val), tz=timezone.utc).isoformat()
    if isinstance(raw_val, str) and raw_val.strip():
        return raw_val.strip()
    return None


def normalize_himalayas_item(
    item: dict[str, Any],
    *,
    tech_only: bool = True,
    collected_at: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """
    Map one raw Himalayas API object into a JobIngestRecord-compatible dict.
    Preserves mandatory `applicationLink` unchanged as `source_url`.
    """
    if not isinstance(item, dict):
        return None, "malformed"

    title = unescape(str(item.get("title") or "")).strip()
    company = unescape(str(item.get("companyName") or "")).strip()
    description = str(item.get("description") or "").strip()
    source_url = item.get("applicationLink")
    external_id = str(item.get("guid") or source_url or "").strip() or None

    if not title or not company or not description or not source_url:
        return None, "missing_required_fields"

    categories = [
        str(c).strip()
        for c in [*(item.get("parentCategories") or []), *(item.get("categories") or [])]
        if str(c).strip()
    ]
    tech_category = classify_tech_category(
        title, categories=categories, description=description
    )
    if tech_only and tech_category == "Non-Tech":
        return None, "non_tech"

    loc_restrictions = item.get("locationRestrictions")
    raw_locs = (
        [str(x).strip() for x in loc_restrictions if str(x).strip()]
        if isinstance(loc_restrictions, list)
        else None
    )
    location = format_location_string(location_restrictions=raw_locs)
    country = classify_country_region(location, raw_locs)
    collected = collected_at or datetime.now(timezone.utc).isoformat()

    exp_level = normalize_experience_level(item.get("seniority"))
    emp_type = normalize_employment_type(item.get("employmentType"))

    salary_info: dict[str, Any] = {}
    if item.get("minSalary") is not None or item.get("maxSalary") is not None:
        salary_info = {
            "min": item.get("minSalary"),
            "max": item.get("maxSalary"),
            "currency": item.get("currency"),
            "period": item.get("salaryPeriod"),
        }

    return (
        {
            "title": title[:255],
            "company": company[:255],
            "location": location,
            "description": description,
            "required_skills": [],  # Himalayas provides category slugs, not verified skills
            "source_url": str(source_url).strip(),
            "source_name": "himalayas",
            "external_id": external_id,
            "employment_type": emp_type,
            "experience_level": exp_level,
            "posted_at": _parse_epoch_or_iso(item.get("pubDate")),
            "job_metadata": {
                "categories": item.get("categories") or [],
                "parent_categories": item.get("parentCategories") or [],
                "location_restrictions": raw_locs if raw_locs is not None else [],
                "salary": salary_info or None,
                "expiry_date": _parse_epoch_or_iso(item.get("expiryDate")),
                "provenance": _build_provenance(
                    source_name="himalayas",
                    external_id=external_id,
                    source_url=str(source_url).strip(),
                    country=country,
                    job_category=tech_category,
                    collected_at=collected,
                ),
            },
        },
        None,
    )


def fetch_himalayas_jobs(
    *,
    search_queries: list[dict[str, Any]] | None = None,
    target_count: int = 260,
    tech_only: bool = True,
    timeout_seconds: float = 15.0,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Fetch real India-eligible & global tech roles from Himalayas' official public API.
    """
    default_searches = search_queries or [
        {"country": "IN", "q": "Software Engineer", "pages": 3},
        {"country": "IN", "q": "Backend Developer", "pages": 2},
        {"country": "IN", "q": "Frontend Developer", "pages": 2},
        {"country": "IN", "q": "Data Scientist", "pages": 2},
        {"country": "IN", "q": "Machine Learning", "pages": 2},
        {"country": "IN", "q": "Data Analyst", "pages": 2},
        {"country": "IN", "q": "DevOps Engineer", "pages": 2},
        {"country": "IN", "q": "Cloud Engineer", "pages": 2},
        {"country": "IN", "q": "Junior Software", "pages": 2},
        {"q": "Python Backend", "pages": 2},
    ]

    collected = datetime.now(timezone.utc).isoformat()
    seen_ids: set[str] = set()
    records: list[dict[str, Any]] = []
    stats = {
        "source": "himalayas",
        "raw_fetched": 0,
        "within_batch_duplicates": 0,
        "rejected_non_tech": 0,
        "rejected_malformed": 0,
        "truncated_by_target_limit": 0,
        "accepted": 0,
    }

    for search_cfg in default_searches:
        if len(records) >= target_count:
            break
        max_pages = int(search_cfg.get("pages", 1))
        for page in range(1, max_pages + 1):
            if len(records) >= target_count:
                break
            params: dict[str, Any] = {"q": search_cfg["q"], "page": page}
            if search_cfg.get("country"):
                params["country"] = search_cfg["country"]

            data = _fetch_json_url(
                "https://himalayas.app/jobs/api/search",
                params=params,
                timeout_seconds=timeout_seconds,
            )
            raw_jobs = data.get("jobs", []) if isinstance(data, dict) else []
            if not raw_jobs:
                break
            stats["raw_fetched"] += len(raw_jobs)

            for idx, item in enumerate(raw_jobs):
                ext_id = (
                    str(item.get("guid") or item.get("applicationLink") or "").strip()
                    if isinstance(item, dict)
                    else ""
                )
                if ext_id and ext_id in seen_ids:
                    stats["within_batch_duplicates"] += 1
                    continue
                record, reason = normalize_himalayas_item(
                    item, tech_only=tech_only, collected_at=collected
                )
                if reason == "non_tech":
                    stats["rejected_non_tech"] += 1
                    continue
                if reason is not None or record is None:
                    stats["rejected_malformed"] += 1
                    continue
                if ext_id:
                    seen_ids.add(ext_id)
                records.append(record)
                if len(records) >= target_count:
                    stats["truncated_by_target_limit"] += len(raw_jobs) - (idx + 1)
                    break

            time.sleep(0.35)

    stats["accepted"] = len(records)
    return records, stats


def compute_catalog_quality_report(db: Session) -> dict[str, Any]:
    """Compute factual quality, provenance, distribution, and missingness metrics over stored jobs."""
    jobs = list(db.scalars(select(Job).order_by(Job.created_at)))
    total = len(jobs)

    by_source: dict[str, int] = {}
    by_country: dict[str, int] = {}
    by_category: dict[str, int] = {}
    by_experience: dict[str, int] = {}
    by_origin: dict[str, int] = {}
    provenance_count = 0

    missing_exp = 0
    missing_emp = 0
    empty_skills = 0
    missing_location = 0
    missing_posted_at = 0
    missing_source_url = 0

    seen_title_company: set[tuple[str, str]] = set()
    same_title_company_dups = 0
    seen_title_company_loc: set[tuple[str, str, str]] = set()
    exact_identity_dups = 0

    for j in jobs:
        src = j.source_name or "unknown"
        by_source[src] = by_source.get(src, 0) + 1

        meta = j.job_metadata if isinstance(j.job_metadata, dict) else {}
        prov = meta.get("provenance") if isinstance(meta.get("provenance"), dict) else None
        if prov is not None:
            provenance_count += 1
            country = str(prov.get("country") or "Unspecified")
            category = str(prov.get("job_category") or "Other")
            origin = str(prov.get("data_origin") or "unknown")
        else:
            country = classify_country_region(j.location)
            raw_cat = meta.get("category")
            category = classify_tech_category(
                j.title,
                categories=[str(raw_cat)] if raw_cat else [],
                description=j.description,
            )
            origin = "real" if src == "remotive" else "untagged"

        by_country[country] = by_country.get(country, 0) + 1
        by_category[category] = by_category.get(category, 0) + 1
        by_origin[origin] = by_origin.get(origin, 0) + 1

        exp_key = j.experience_level or "Unspecified"
        by_experience[exp_key] = by_experience.get(exp_key, 0) + 1

        if not j.experience_level:
            missing_exp += 1
        if not j.employment_type:
            missing_emp += 1
        if not j.required_skills:
            empty_skills += 1
        if not j.location:
            missing_location += 1
        if j.posted_at is None:
            missing_posted_at += 1
        if not j.source_url:
            missing_source_url += 1

        tc_key = (j.title.strip().lower(), j.company.strip().lower())
        if tc_key in seen_title_company:
            same_title_company_dups += 1
        else:
            seen_title_company.add(tc_key)

        tcl_key = (
            j.title.strip().lower(),
            j.company.strip().lower(),
            (j.location or "").strip().lower(),
        )
        if tcl_key in seen_title_company_loc:
            exact_identity_dups += 1
        else:
            seen_title_company_loc.add(tcl_key)

    return {
        "total_jobs": total,
        "by_source": dict(sorted(by_source.items(), key=lambda x: (-x[1], x[0]))),
        "by_country": dict(sorted(by_country.items(), key=lambda x: (-x[1], x[0]))),
        "by_category": dict(sorted(by_category.items(), key=lambda x: (-x[1], x[0]))),
        "by_experience_level": dict(sorted(by_experience.items(), key=lambda x: (-x[1], x[0]))),
        "by_data_origin": by_origin,
        "provenance_attached_count": provenance_count,
        "missing_fields": {
            "experience_level_missing": missing_exp,
            "employment_type_missing": missing_emp,
            "required_skills_empty": empty_skills,
            "location_missing": missing_location,
            "posted_at_missing": missing_posted_at,
            "source_url_missing": missing_source_url,
        },
        "duplicate_audit": {
            "exact_title_company_location_duplicates": exact_identity_dups,
            "same_title_and_company_different_location_or_source": same_title_company_dups,
        },
    }


def reconcile_ingestion_batches(batches: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Compute strict 1-to-1 accounting across fetch and DB-ingest outcomes.

    Every fetched raw record must land in exactly one mutually exclusive outcome:
    inserted, within_batch_duplicates, db_duplicates_skipped, rejected_non_tech,
    rejected_malformed, truncated_by_target_limit, or failed.
    """
    outcome_keys = (
        "inserted",
        "within_batch_duplicates",
        "db_duplicates_skipped",
        "rejected_non_tech",
        "rejected_malformed",
        "truncated_by_target_limit",
        "failed",
    )

    def _empty_bucket() -> dict[str, Any]:
        return {
            "raw_fetched": 0,
            **{k: 0 for k in outcome_keys},
            "accounted_total": 0,
            "unaccounted_delta": 0,
            "reconciled": True,
        }

    def _finalize(bucket: dict[str, Any]) -> dict[str, Any]:
        accounted = sum(int(bucket[k]) for k in outcome_keys)
        delta = int(bucket["raw_fetched"]) - accounted
        bucket["accounted_total"] = accounted
        bucket["unaccounted_delta"] = delta
        bucket["reconciled"] = delta == 0
        return bucket

    by_batch: list[dict[str, Any]] = []
    by_source: dict[str, dict[str, Any]] = {}
    overall = _empty_bucket()

    for batch in batches:
        fetch_stats = batch.get("fetch_stats") or {}
        ingest = batch.get("ingest") or {}
        source = str(fetch_stats.get("source") or ingest.get("source_name") or "unknown")
        category = fetch_stats.get("category")

        row = _empty_bucket()
        row["source"] = source
        if category is not None:
            row["category"] = category

        row["raw_fetched"] = int(fetch_stats.get("raw_fetched", 0))
        row["within_batch_duplicates"] = int(fetch_stats.get("within_batch_duplicates", 0))
        row["rejected_non_tech"] = int(fetch_stats.get("rejected_non_tech", 0))
        row["rejected_malformed"] = int(fetch_stats.get("rejected_malformed", 0))
        row["truncated_by_target_limit"] = int(fetch_stats.get("truncated_by_target_limit", 0))
        row["inserted"] = int(ingest.get("inserted", 0))
        row["db_duplicates_skipped"] = int(ingest.get("skipped_duplicates", 0))
        row["failed"] = int(ingest.get("failed", 0))
        _finalize(row)
        by_batch.append(row)

        src_bucket = by_source.setdefault(source, _empty_bucket())
        src_bucket["raw_fetched"] += row["raw_fetched"]
        overall["raw_fetched"] += row["raw_fetched"]
        for key in outcome_keys:
            src_bucket[key] += row[key]
            overall[key] += row[key]

    for bucket in by_source.values():
        _finalize(bucket)
    _finalize(overall)

    return {
        "by_batch": by_batch,
        "by_source": by_source,
        "overall": overall,
    }


def rollback_ingested_version(
    db: Session,
    processing_version: str = JM3_PROCESSING_VERSION,
    *,
    dry_run: bool = True,
) -> dict[str, Any]:
    """
    Safely preview or remove only jobs tagged with a specific provenance processing_version.

    Legacy baseline jobs lacking that processing_version tag are never modified or deleted.
    """
    version_expr = func.coalesce(
        Job.job_metadata["provenance"]["processing_version"].astext,
        "",
    )
    is_target = version_expr == processing_version

    before_count = int(db.scalar(select(func.count(Job.id))) or 0)
    matching_stage_count = int(
        db.scalar(select(func.count(Job.id)).where(is_target)) or 0
    )
    remaining_rows = db.execute(
        select(Job.source_name, func.count(Job.id))
        .where(~is_target)
        .group_by(Job.source_name)
    ).all()
    remaining_sources_preview = {
        (src or "unknown"): int(cnt) for src, cnt in remaining_rows
    }
    remaining_baseline_count = sum(remaining_sources_preview.values())

    deleted_count = 0
    if not dry_run and matching_stage_count > 0:
        res = db.execute(delete(Job).where(is_target))
        deleted_count = int(res.rowcount or 0)
        db.commit()

    return {
        "processing_version": processing_version,
        "dry_run": dry_run,
        "before_count": before_count,
        "matching_stage_count": matching_stage_count,
        "remaining_baseline_count": remaining_baseline_count,
        "remaining_sources_preview": remaining_sources_preview,
        "deleted_count": deleted_count,
    }


def audit_and_prune_nontech_stage_jobs(
    db: Session,
    processing_version: str = JM3_PROCESSING_VERSION,
    *,
    dry_run: bool = True,
) -> dict[str, Any]:
    """
    Re-audit jobs tagged with a specific provenance processing_version using the current
    `classify_tech_category` filter and optionally prune confirmed Non-Tech Stage records.

    Baseline records lacking `processing_version` are never evaluated or touched.
    """
    version_expr = func.coalesce(
        Job.job_metadata["provenance"]["processing_version"].astext,
        "",
    )
    stage_jobs = list(
        db.scalars(
            select(Job)
            .where(version_expr == processing_version)
            .order_by(Job.source_name, Job.created_at)
        )
    )

    candidates: list[dict[str, Any]] = []
    candidate_ids = []
    for job in stage_jobs:
        meta = job.job_metadata if isinstance(job.job_metadata, dict) else {}
        src = job.source_name or ""
        if src == "remotive":
            cats = [str(meta.get("category"))] if meta.get("category") else []
        elif src == "jobicy":
            cats = [str(x) for x in (meta.get("industries") or []) if str(x).strip()]
        else:
            cats = [
                str(x)
                for x in [
                    *(meta.get("parent_categories") or []),
                    *(meta.get("categories") or []),
                ]
                if str(x).strip()
            ]
        reclassified = classify_tech_category(
            job.title, categories=cats, description=job.description
        )
        if reclassified == "Non-Tech":
            candidate_ids.append(job.id)
            candidates.append(
                {
                    "id": str(job.id),
                    "source_name": job.source_name,
                    "title": job.title,
                    "company": job.company,
                    "external_id": job.external_id,
                    "raw_categories": cats,
                    "reclassified_category": reclassified,
                }
            )

    referenced_applications = 0
    if candidate_ids:
        referenced_applications = int(
            db.scalar(
                select(func.count(Application.id)).where(
                    Application.job_id.in_(candidate_ids)
                )
            )
            or 0
        )

    deleted_count = 0
    if not dry_run and candidate_ids:
        if referenced_applications > 0:
            raise RuntimeError(
                "Refusing to delete candidate jobs referenced by user applications."
            )
        res = db.execute(delete(Job).where(Job.id.in_(candidate_ids)))
        deleted_count = int(res.rowcount or 0)
        db.commit()

    return {
        "processing_version": processing_version,
        "dry_run": dry_run,
        "stage_jobs_audited": len(stage_jobs),
        "nontech_candidates_found": len(candidates),
        "referenced_applications": referenced_applications,
        "deleted_count": deleted_count,
        "candidates": candidates,
    }


def _parse_utc_datetime(raw_val: Any) -> datetime | None:
    if isinstance(raw_val, datetime):
        return (
            raw_val.replace(tzinfo=timezone.utc)
            if raw_val.tzinfo is None
            else raw_val.astimezone(timezone.utc)
        )
    if isinstance(raw_val, (int, float)) and raw_val > 0:
        return datetime.fromtimestamp(float(raw_val), tz=timezone.utc)
    if isinstance(raw_val, str) and raw_val.strip():
        text = raw_val.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
            return (
                parsed.replace(tzinfo=timezone.utc)
                if parsed.tzinfo is None
                else parsed.astimezone(timezone.utc)
            )
        except ValueError:
            return None
    return None


def prune_expired_and_stale_jobs(
    db: Session,
    *,
    prune_expired: bool = False,
    max_age_days: int | None = None,
    now: datetime | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """
    Safely delete expired jobs (metadata expiry_date < now) and/or stale jobs older
    than `max_age_days`, strictly skipping any job referenced by user applications.
    """
    if max_age_days is not None and max_age_days <= 0:
        raise ValueError("max_age_days must be positive.")

    if not prune_expired and max_age_days is None:
        return {
            "dry_run": dry_run,
            "prune_expired": False,
            "max_age_days": None,
            "expired_matched": 0,
            "stale_matched": 0,
            "skipped_referenced_by_applications": 0,
            "deleted_count": 0,
        }

    ref_now = _parse_utc_datetime(now) if now is not None else datetime.now(timezone.utc)
    assert ref_now is not None
    stale_cutoff = ref_now - timedelta(days=max_age_days) if max_age_days is not None else None

    referenced_job_ids = set(db.scalars(select(Application.job_id).distinct()))
    all_jobs = list(db.scalars(select(Job)))

    expired_matched = 0
    stale_matched = 0
    skipped_referenced = 0
    delete_ids = []

    for job in all_jobs:
        meta = job.job_metadata if isinstance(job.job_metadata, dict) else {}
        is_expired = False
        if prune_expired:
            exp_dt = _parse_utc_datetime(meta.get("expiry_date"))
            if exp_dt is not None and exp_dt < ref_now:
                is_expired = True
                expired_matched += 1

        is_stale = False
        if stale_cutoff is not None:
            ref_dt = _parse_utc_datetime(job.posted_at) or _parse_utc_datetime(job.created_at)
            if ref_dt is not None and ref_dt < stale_cutoff:
                is_stale = True
                stale_matched += 1

        if not is_expired and not is_stale:
            continue

        if job.id in referenced_job_ids:
            skipped_referenced += 1
            continue

        delete_ids.append(job.id)

    deleted_count = 0
    if not dry_run and delete_ids:
        res = db.execute(delete(Job).where(Job.id.in_(delete_ids)))
        deleted_count = int(res.rowcount or 0)
        db.commit()

    return {
        "dry_run": dry_run,
        "prune_expired": prune_expired,
        "max_age_days": max_age_days,
        "expired_matched": expired_matched,
        "stale_matched": stale_matched,
        "skipped_referenced_by_applications": skipped_referenced,
        "deleted_count": deleted_count,
    }
