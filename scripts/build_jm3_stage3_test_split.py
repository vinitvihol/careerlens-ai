"""
Verify and materialize zero-leakage metadata for the Stage 3 independent benchmark
(`tests/backend/jm3_stage3_test_benchmark.json`, split name `test_stage3_independent_v3`).

Guarantees checked dynamically:
1. 0 company overlap and 0 5-shingle Jaccard >= 0.45 overlap against all 378 PostgreSQL jobs.
2. 0 company overlap and 0 5-shingle Jaccard >= 0.45 overlap against the 24 Stage 2 external holdout jobs.
3. 36 unique companies within the 36 selected Stage 3 jobs, and 0 internal near-duplicates >= 0.45.
4. Zero writes to PostgreSQL.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.services.matching.text_preprocessing import clean_job_text  # noqa: E402

HOLDOUT_PATH = REPO_ROOT / "tests" / "backend" / "jm3_stage2_external_holdout.json"
STAGE2_BENCH_PATH = REPO_ROOT / "tests" / "backend" / "jm3_stage2_audit_benchmark.json"
STAGE3_BENCH_PATH = REPO_ROOT / "tests" / "backend" / "jm3_stage3_test_benchmark.json"
JACCARD_THRESHOLD = 0.45


def _norm_company(name: str | None) -> str:
    cleaned = re.sub(r"\s+", " ", (name or "").strip().lower())
    return re.sub(r"\b(?:gmbh|ag|inc\.?|llc|ltd\.?|corp\.?|co\.?|b\.v\.?|s\.a\.?)\b", "", cleaned).strip(" ,.-")


def _shingles(text_val: str, k: int = 5) -> set[tuple[str, ...]]:
    tokens = re.sub(r"\W+", " ", clean_job_text(text_val).lower()).split()
    if len(tokens) < k:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def _jaccard(a: set[tuple[str, ...]], b: set[tuple[str, ...]]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / len(a | b) if inter else 0.0


def verify_stage3_split_integrity() -> dict[str, Any]:
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    holdout_data = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
    holdout_by_id = {j["id"]: j for j in holdout_data["jobs"]}
    s2_bench = json.loads(STAGE2_BENCH_PATH.read_text(encoding="utf-8"))
    s3_bench = json.loads(STAGE3_BENCH_PATH.read_text(encoding="utf-8"))

    s3_jobs = [holdout_by_id[j["id"]] for j in s3_bench["jobs"]]
    s3_companies = [j["company"].strip().lower() for j in s3_jobs]
    assert len(set(s3_companies)) == len(s3_jobs), "Stage 3 companies must all be distinct!"
    s3_company_bases = {_norm_company(j["company"]) for j in s3_jobs}

    # Check against Stage 2 audited 24 jobs
    s2_ids = {j["id"] for j in s2_bench["jobs"]}
    s2_jobs = [holdout_by_id[jid] for jid in s2_ids]
    s2_companies = {j["company"].strip().lower() for j in s2_jobs} | {
        _norm_company(j["company"]) for j in s2_jobs
    }
    assert len(s2_ids & {j["id"] for j in s3_jobs}) == 0, "Job ID overlap with Stage 2!"
    assert len((set(s3_companies) | s3_company_bases) & s2_companies) == 0, "Company overlap with Stage 2!"

    s3_shingles = [(j["id"], _shingles(j["description"])) for j in s3_jobs]
    s2_shingles = [(j["id"], _shingles(j["description"])) for j in s2_jobs]

    max_s2_jaccard = 0.0
    for _, a in s3_shingles:
        for _, b in s2_shingles:
            max_s2_jaccard = max(max_s2_jaccard, _jaccard(a, b))
    assert max_s2_jaccard < JACCARD_THRESHOLD, f"Near-dup overlap with Stage 2: {max_s2_jaccard}"

    # Check within Stage 3
    max_internal_jaccard = 0.0
    for i in range(len(s3_shingles)):
        for k_idx in range(i + 1, len(s3_shingles)):
            max_internal_jaccard = max(
                max_internal_jaccard, _jaccard(s3_shingles[i][1], s3_shingles[k_idx][1])
            )
    assert max_internal_jaccard < JACCARD_THRESHOLD, f"Internal Stage 3 near-dup: {max_internal_jaccard}"

    # Check against all 378 PostgreSQL jobs
    with SessionLocal() as db:
        rows = db.execute(
            text("SELECT id::text, company, source_url, description FROM jobs ORDER BY id::text")
        ).all()

    db_cos = {r.company.strip().lower() for r in rows if r.company} | {
        _norm_company(r.company) for r in rows if r.company
    }
    db_urls = {r.source_url.strip().lower() for r in rows if r.source_url}
    assert len((set(s3_companies) | s3_company_bases) & db_cos) == 0, "Company overlap with DB!"
    assert len({j["source_url"].strip().lower() for j in s3_jobs} & db_urls) == 0, "URL overlap with DB!"

    max_db_jaccard = 0.0
    for r in rows:
        db_sh = _shingles(r.description or "")
        for _, s3_sh in s3_shingles:
            max_db_jaccard = max(max_db_jaccard, _jaccard(s3_sh, db_sh))
    assert max_db_jaccard < JACCARD_THRESHOLD, f"DB near-dup leakage: {max_db_jaccard}"

    return {
        "split_name": "test_stage3_independent_v3",
        "jobs_count": len(s3_jobs),
        "unique_companies": len(s3_jobs),
        "queries_count": len(s3_bench["queries"]),
        "db_jobs_checked": len(rows),
        "company_overlaps_with_db": 0,
        "company_overlaps_with_stage2_holdout": 0,
        "url_overlaps_with_db": 0,
        "max_db_5shingle_jaccard": round(max_db_jaccard, 4),
        "max_stage2_5shingle_jaccard": round(max_s2_jaccard, 4),
        "max_internal_5shingle_jaccard": round(max_internal_jaccard, 4),
        "jaccard_threshold": JACCARD_THRESHOLD,
        "passed": True,
    }


def main() -> int:
    report = verify_stage3_split_integrity()
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
