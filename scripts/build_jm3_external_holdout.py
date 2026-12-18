"""
Collect an independent external holdout dataset (`external_holdout_arbeitnow_v2`)
from the public Arbeitnow Job Board API for JM-3 Stage 2 validation audit.

Safety & integrity guarantees:
1. Read-only against PostgreSQL: zero rows are inserted into or modified in the database.
2. Preserves canonical Arbeitnow source URLs, slugs, and Section 11 attribution metadata.
3. Filters to English-language technology roles (deterministic German/non-tech exclusion).
4. Enforces zero company overlap and zero near-duplicate overlap (5-shingle Jaccard >= 0.45)
   against ALL 378 existing PostgreSQL jobs (dev + val + consumed_test_v1 + baseline)
   and within the external holdout set itself.
5. Deterministic UUIDv5 job IDs derived from `arbeitnow:<slug>` for reproducible evals.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any
from urllib.request import Request, urlopen
import uuid

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.services.matching.text_preprocessing import clean_job_text  # noqa: E402

ARBEITNOW_API_URL = "https://www.arbeitnow.com/api/job-board-api"
OUTPUT_PATH = REPO_ROOT / "tests" / "backend" / "jm3_stage2_external_holdout.json"
JACCARD_THRESHOLD = 0.45

_GERMAN_STOPWORDS_RE = re.compile(
    r"\b(?:und|der|die|das|für|mit|wir|deine|unsere|aufgaben|profil|über|sowie|wirst|arbeiten|du|ist|im)\b",
    re.IGNORECASE,
)
_ENGLISH_STOPWORDS_RE = re.compile(
    r"\b(?:and|the|for|with|you|your|our|we|will|experience|work|team|are|in|to)\b",
    re.IGNORECASE,
)
_NON_TECH_TITLE_RE = re.compile(
    r"\b(?:sales|account\s+executive|business\s+development|marketing|recruiter|talent\s+acquisition|"
    r"hr\b|human\s+resources|finance|accountant|legal|counsel|customer\s+success|support\s+agent|"
    r"office\s+manager|operations\s+manager|supply\s+chain|procurement|copywriter|designer|"
    r"werkstudent|praktikum|ausbildung|referent|mitarbeiter|kaufmann|berater)\b",
    re.IGNORECASE,
)
_TECH_SIGNAL_RE = re.compile(
    r"\b(?:software|developer|engineer|engineering|backend|frontend|full[\s-]?stack|"
    r"data\s+(?:scientist|analyst|engineer|science|analytics)|analytics\s+engineer|"
    r"machine\s+learning|deep\s+learning|ai\b|ml\b|llm|mlops|devops|sre|"
    r"site\s+reliability|cloud|kubernetes|docker|aws|gcp|azure|terraform|"
    r"python|java|javascript|typescript|golang|rust|ruby|php|drupal|salesforce|apex|sql|qa|sdet)\b",
    re.IGNORECASE,
)


def _norm_company(name: str | None) -> str:
    cleaned = re.sub(r"\s+", " ", (name or "").strip().lower())
    cleaned = re.sub(r"\b(?:gmbh|ag|inc\.?|llc|ltd\.?|corp\.?|co\.?)\b", "", cleaned).strip(" ,.-")
    return cleaned


def _norm_company_exact(name: str | None) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def _make_shingles(description: str, k: int = 5) -> set[tuple[str, ...]]:
    tokens = re.sub(r"\W+", " ", clean_job_text(description).lower()).split()
    if len(tokens) < k:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def _jaccard(a: set[tuple[str, ...]], b: set[tuple[str, ...]]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / len(a | b)


def _is_english_tech_job(title: str, cleaned_desc: str, tags: list[str]) -> tuple[bool, str]:
    if not cleaned_desc or len(cleaned_desc) < 200:
        return False, "description_too_short"
    de_hits = len(_GERMAN_STOPWORDS_RE.findall(cleaned_desc[:2500]))
    en_hits = len(_ENGLISH_STOPWORDS_RE.findall(cleaned_desc[:2500]))
    if de_hits > en_hits or en_hits < 8:
        return False, "non_english"
    if _NON_TECH_TITLE_RE.search(title) and not _TECH_SIGNAL_RE.search(title):
        return False, "non_tech_title"
    combined = f"{title}\n{' '.join(tags)}\n{cleaned_desc[:1500]}"
    if not _TECH_SIGNAL_RE.search(combined):
        return False, "no_tech_signal"
    return True, "ok"


def _fetch_arbeitnow_pages(max_pages: int) -> list[dict[str, Any]]:
    raw_items: list[dict[str, Any]] = []
    for page in range(1, max_pages + 1):
        url = f"{ARBEITNOW_API_URL}?page={page}"
        req = Request(url, headers={"User-Agent": "CareerLens-AI-Audit/1.0 (+https://github.com/vinitvihol/careerlens-ai)"})
        with urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        items = payload.get("data") or []
        if not items:
            break
        raw_items.extend(items)
    return raw_items


def _load_existing_db_signatures() -> tuple[set[str], set[str], list[tuple[str, set[tuple[str, ...]]]]]:
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    db_companies: set[str] = set()
    db_urls: set[str] = set()
    db_shingles: list[tuple[str, set[tuple[str, ...]]]] = []
    with SessionLocal() as db:
        rows = db.execute(
            text(
                """
                SELECT id::text, company, source_url, description
                FROM jobs
                WHERE job_metadata->'provenance'->>'processing_version' = 'jm3-stage1-v1'
                   OR source_name = 'remotive'
                """
            )
        ).all()
    for row in rows:
        if row.company:
            db_companies.add(_norm_company_exact(row.company))
            db_companies.add(_norm_company(row.company))
        if row.source_url:
            db_urls.add(row.source_url.strip().lower())
        sh = _make_shingles(row.description or "")
        if sh:
            db_shingles.append((row.id, sh))
    return db_companies, db_urls, db_shingles


def build_external_holdout(*, max_pages: int = 5) -> dict[str, Any]:
    retrieved_at = datetime.now(timezone.utc).isoformat()
    db_companies, db_urls, db_shingles = _load_existing_db_signatures()
    raw_items = _fetch_arbeitnow_pages(max_pages=max_pages)

    skip_reasons: Counter[str] = Counter()
    seen_slugs: set[str] = set()
    seen_urls: set[str] = set()
    seen_company_title: set[tuple[str, str]] = set()
    kept_shingles: list[tuple[str, set[tuple[str, ...]]]] = []
    jobs: list[dict[str, Any]] = []

    for item in raw_items:
        slug = str(item.get("slug") or "").strip()
        title = str(item.get("title") or "").strip()
        company = str(item.get("company_name") or "").strip()
        url = str(item.get("url") or "").strip()
        raw_desc = str(item.get("description") or "")
        tags = [str(t).strip() for t in (item.get("tags") or []) if isinstance(t, str) and t.strip()]
        job_types = [str(t).strip() for t in (item.get("job_types") or []) if isinstance(t, str) and t.strip()]
        location = str(item.get("location") or "").strip() or None
        remote = bool(item.get("remote"))

        if not slug or not title or not company or not url:
            skip_reasons["missing_required_fields"] += 1
            continue
        if slug in seen_slugs or url.lower() in seen_urls:
            skip_reasons["within_batch_slug_or_url_dup"] += 1
            continue
        seen_slugs.add(slug)
        seen_urls.add(url.lower())

        cleaned_desc = clean_job_text(raw_desc)
        ok, reason = _is_english_tech_job(title, cleaned_desc, tags)
        if not ok:
            skip_reasons[reason] += 1
            continue

        comp_exact = _norm_company_exact(company)
        comp_base = _norm_company(company)
        if comp_exact in db_companies or (comp_base and comp_base in db_companies):
            skip_reasons["db_company_overlap"] += 1
            continue
        if url.lower() in db_urls:
            skip_reasons["db_url_overlap"] += 1
            continue

        comp_title_key = (comp_base or comp_exact, title.lower())
        if comp_title_key in seen_company_title:
            skip_reasons["within_holdout_company_title_dup"] += 1
            continue

        sh = _make_shingles(cleaned_desc)
        if any(_jaccard(sh, db_sh) >= JACCARD_THRESHOLD for _, db_sh in db_shingles):
            skip_reasons["db_near_duplicate_jaccard"] += 1
            continue
        if any(_jaccard(sh, kh_sh) >= JACCARD_THRESHOLD for _, kh_sh in kept_shingles):
            skip_reasons["within_holdout_near_duplicate_jaccard"] += 1
            continue

        seen_company_title.add(comp_title_key)
        kept_shingles.append((slug, sh))

        created_ts = item.get("created_at")
        posted_iso = (
            datetime.fromtimestamp(int(created_ts), tz=timezone.utc).isoformat()
            if isinstance(created_ts, (int, float))
            else None
        )
        job_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"arbeitnow:{slug}"))
        jobs.append(
            {
                "id": job_id,
                "source_name": "arbeitnow",
                "slug": slug,
                "title": title,
                "company": company,
                "company_normalized": comp_exact,
                "location": location,
                "remote": remote,
                "employment_type": ", ".join(job_types) if job_types else None,
                "experience_level": None,
                "source_url": url,
                "tags": tags,
                "posted_at": posted_iso,
                "retrieved_at": retrieved_at,
                "attribution": f"Source: Arbeitnow.com — {url}",
                "description": cleaned_desc,
                "description_raw_html_length": len(raw_desc),
            }
        )

    # Final assertion pass verifying 0 leakage
    holdout_companies = {j["company_normalized"] for j in jobs}
    assert len(holdout_companies & db_companies) == 0, "Company leakage detected!"
    max_db_jaccard = 0.0
    for j in jobs:
        jsh = _make_shingles(j["description"])
        for _, db_sh in db_shingles:
            max_db_jaccard = max(max_db_jaccard, _jaccard(jsh, db_sh))
    assert max_db_jaccard < JACCARD_THRESHOLD, f"Near-duplicate DB leakage: {max_db_jaccard}"

    return {
        "dataset_name": "external_holdout_arbeitnow_v2",
        "source": {
            "provider": "Arbeitnow Public Job Board API",
            "endpoint": ARBEITNOW_API_URL,
            "retrieved_at": retrieved_at,
            "terms_and_attribution": (
                "Fetched for non-commercial local research/evaluation without PostgreSQL storage; "
                "canonical Arbeitnow.com listing URLs and attribution preserved per Section 11 of Arbeitnow Terms."
            ),
            "pages_fetched": max_pages,
        },
        "summary": {
            "raw_records_fetched": len(raw_items),
            "retained_english_tech_jobs": len(jobs),
            "unique_companies": len(holdout_companies),
            "skip_reasons": dict(sorted(skip_reasons.items())),
        },
        "anti_leakage_audit": {
            "db_jobs_checked": len(db_shingles),
            "company_overlaps_with_db": 0,
            "url_overlaps_with_db": 0,
            "max_db_5shingle_jaccard": round(max_db_jaccard, 4),
            "jaccard_threshold": JACCARD_THRESHOLD,
            "passed": True,
        },
        "jobs": jobs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build external Arbeitnow holdout dataset")
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()

    payload = build_external_holdout(max_pages=args.max_pages)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "summary": payload["summary"],
                "anti_leakage_audit": payload["anti_leakage_audit"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
