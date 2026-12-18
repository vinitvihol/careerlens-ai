"""Manual CLI entrypoint for ingesting real jobs into CareerLens AI."""

import argparse
import json
from pathlib import Path
import sys
import time

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import SessionLocal  # noqa: E402
from app.services.job_ingestion_service import (  # noqa: E402
    compute_catalog_quality_report,
    fetch_himalayas_jobs,
    fetch_jobicy_jobs,
    fetch_remotive_jobs,
    fetch_remotive_jobs_with_stats,
    ingest_from_json_file,
    ingest_job_records,
    reconcile_ingestion_batches,
    rollback_ingested_version,
)


def _run_jm3_stage1(db) -> dict:
    """Acquire verified real tech jobs from Jobicy, Himalayas, and Remotive."""
    summary: dict = {"batches": []}

    # 1. Jobicy (India + dev + data-science + engineering)
    jic_records, jic_stats = fetch_jobicy_jobs(tech_only=True)
    jic_ingest = ingest_job_records(db, jic_records, default_source_name="jobicy")
    summary["batches"].append({"fetch_stats": jic_stats, "ingest": jic_ingest.model_dump()})

    # 2. Himalayas (India-eligible + global tech)
    him_records, him_stats = fetch_himalayas_jobs(target_count=260, tech_only=True)
    him_ingest = ingest_job_records(db, him_records, default_source_name="himalayas")
    summary["batches"].append({"fetch_stats": him_stats, "ingest": him_ingest.model_dump()})

    # 3. Remotive (tech categories spaced >32s apart to respect <=2 req/min limit)
    for idx, cat in enumerate(("software-dev", "data", "devops")):
        if idx > 0:
            time.sleep(32)
        rem_records, rem_stats = fetch_remotive_jobs_with_stats(
            limit=50, category=cat, tech_only=True
        )
        rem_ingest = ingest_job_records(db, rem_records, default_source_name="remotive")
        summary["batches"].append(
            {
                "fetch_stats": rem_stats,
                "ingest": rem_ingest.model_dump(),
            }
        )

    summary["reconciliation"] = reconcile_ingestion_batches(summary["batches"])
    summary["catalog_report"] = compute_catalog_quality_report(db)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest jobs into CareerLens AI.")
    parser.add_argument("--file", type=Path, help="Path to a structured JSON job dataset.")
    parser.add_argument(
        "--remotive",
        action="store_true",
        help="Fetch public remote jobs from Remotive's API.",
    )
    parser.add_argument(
        "--remotive-category",
        type=str,
        default=None,
        help="Optional Remotive category slug (e.g., software-dev, data, devops).",
    )
    parser.add_argument(
        "--jobicy",
        action="store_true",
        help="Fetch real tech jobs from Jobicy public API v2.",
    )
    parser.add_argument(
        "--himalayas",
        action="store_true",
        help="Fetch real tech jobs from Himalayas public API.",
    )
    parser.add_argument(
        "--jm3-stage1",
        action="store_true",
        help="Run polite multi-source JM-3 Stage 1 ingestion (Jobicy, Himalayas, Remotive).",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Print current PostgreSQL job catalog quality & provenance report.",
    )
    parser.add_argument(
        "--rollback-stage1-dry-run",
        action="store_true",
        help="Preview JM-3 Stage 1 rollback impact without deleting any database rows.",
    )
    parser.add_argument("--limit", type=int, default=25, help="Max jobs/records target.")
    args = parser.parse_args()

    if SessionLocal is None:
        print("Error: DATABASE_URL is not configured.", file=sys.stderr)
        return 1

    if not any([args.file, args.remotive, args.jobicy, args.himalayas, args.jm3_stage1, args.report, args.rollback_stage1_dry_run]):
        parser.print_help()
        return 1

    with SessionLocal() as db:
        if args.rollback_stage1_dry_run:
            print(json.dumps(rollback_ingested_version(db, dry_run=True), indent=2))
            return 0
        if args.report and not any([args.file, args.remotive, args.jobicy, args.himalayas, args.jm3_stage1]):
            print(json.dumps(compute_catalog_quality_report(db), indent=2))
            return 0
        if args.jm3_stage1:
            print(json.dumps(_run_jm3_stage1(db), indent=2))
            return 0
        if args.file:
            result = ingest_from_json_file(db, args.file)
            print(result.model_dump_json(indent=2))
            return 0
        if args.jobicy:
            records, stats = fetch_jobicy_jobs(tech_only=True)
            result = ingest_job_records(db, records, default_source_name="jobicy")
            print(json.dumps({"fetch_stats": stats, "ingest": result.model_dump()}, indent=2))
            return 0
        if args.himalayas:
            records, stats = fetch_himalayas_jobs(target_count=args.limit, tech_only=True)
            result = ingest_job_records(db, records, default_source_name="himalayas")
            print(json.dumps({"fetch_stats": stats, "ingest": result.model_dump()}, indent=2))
            return 0

        records = fetch_remotive_jobs(limit=args.limit, category=args.remotive_category)
        result = ingest_job_records(db, records, default_source_name="remotive")
        print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
