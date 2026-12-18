"""Manual and scheduled CLI entrypoint for ingesting real jobs into CareerLens AI."""

import argparse
import json
from pathlib import Path
import sys
import time
from typing import Any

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
    prune_expired_and_stale_jobs,
    reconcile_ingestion_batches,
    rollback_ingested_version,
)


def _run_jm3_stage1(
    db,
    *,
    prune_expired: bool = False,
    max_age_days: int | None = None,
) -> tuple[dict[str, Any], int]:
    """
    Acquire verified real tech jobs from Jobicy, Himalayas, and Remotive.

    Isolates each provider/category so one transient failure does not abort the rest.
    Returns `(summary, exit_code)` where exit_code is 0 if at least one source
    succeeded, or 1 if every source failed.
    """
    summary: dict[str, Any] = {"batches": [], "errors": []}
    succeeded_batches = 0

    def _run_batch(source: str, fn, *, category: str | None = None) -> None:
        nonlocal succeeded_batches
        try:
            records, fetch_stats = fn()
            ingest_res = ingest_job_records(db, records, default_source_name=source)
            summary["batches"].append(
                {"fetch_stats": fetch_stats, "ingest": ingest_res.model_dump()}
            )
            succeeded_batches += 1
        except Exception as exc:
            db.rollback()
            err_entry = {
                "source": source,
                "category": category,
                "error_type": type(exc).__name__,
                "error": str(exc),
            }
            summary["errors"].append(err_entry)
            print(
                f"[ingest_jobs] Warning: {source}"
                f"{f' ({category})' if category else ''} failed: {type(exc).__name__}: {exc}",
                file=sys.stderr,
            )

    # 1. Jobicy (India + dev + data-science + engineering)
    _run_batch("jobicy", lambda: fetch_jobicy_jobs(tech_only=True))

    # 2. Himalayas (India-eligible + global tech)
    _run_batch("himalayas", lambda: fetch_himalayas_jobs(target_count=260, tech_only=True))

    # 3. Remotive (tech categories spaced >32s apart to respect <=2 req/min limit)
    for idx, cat in enumerate(("software-dev", "data", "devops")):
        if idx > 0:
            time.sleep(32)
        _run_batch(
            "remotive",
            lambda c=cat: fetch_remotive_jobs_with_stats(limit=50, category=c, tech_only=True),
            category=cat,
        )

    if prune_expired or max_age_days is not None:
        if succeeded_batches >= 1:
            summary["prune"] = prune_expired_and_stale_jobs(
                db,
                prune_expired=prune_expired,
                max_age_days=max_age_days,
            )
        else:
            summary["prune"] = {
                "skipped": True,
                "reason": "Pruning skipped because zero ingestion sources succeeded.",
            }

    if summary["batches"]:
        summary["reconciliation"] = reconcile_ingestion_batches(summary["batches"])
    summary["catalog_report"] = compute_catalog_quality_report(db)
    exit_code = 0 if succeeded_batches >= 1 else 1
    return summary, exit_code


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
        "--prune-expired",
        action="store_true",
        help="After successful ingestion, delete jobs whose metadata expiry_date has passed (excluding jobs referenced by applications).",
    )
    parser.add_argument(
        "--max-age-days",
        type=int,
        default=None,
        help="After successful ingestion, delete stale jobs older than N days (excluding jobs referenced by applications).",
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

    if args.max_age_days is not None and args.max_age_days <= 0:
        parser.error("--max-age-days must be a positive integer.")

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
            summary, exit_code = _run_jm3_stage1(
                db,
                prune_expired=args.prune_expired,
                max_age_days=args.max_age_days,
            )
            print(json.dumps(summary, indent=2))
            return exit_code
        if args.file:
            result = ingest_from_json_file(db, args.file)
            print(result.model_dump_json(indent=2))
            return 0
        if args.jobicy:
            records, stats = fetch_jobicy_jobs(tech_only=True)
            result = ingest_job_records(db, records, default_source_name="jobicy")
            payload: dict[str, Any] = {"fetch_stats": stats, "ingest": result.model_dump()}
            if args.prune_expired or args.max_age_days is not None:
                payload["prune"] = prune_expired_and_stale_jobs(
                    db,
                    prune_expired=args.prune_expired,
                    max_age_days=args.max_age_days,
                )
            print(json.dumps(payload, indent=2))
            return 0
        if args.himalayas:
            records, stats = fetch_himalayas_jobs(target_count=args.limit, tech_only=True)
            result = ingest_job_records(db, records, default_source_name="himalayas")
            payload = {"fetch_stats": stats, "ingest": result.model_dump()}
            if args.prune_expired or args.max_age_days is not None:
                payload["prune"] = prune_expired_and_stale_jobs(
                    db,
                    prune_expired=args.prune_expired,
                    max_age_days=args.max_age_days,
                )
            print(json.dumps(payload, indent=2))
            return 0

        records = fetch_remotive_jobs(limit=args.limit, category=args.remotive_category)
        result = ingest_job_records(db, records, default_source_name="remotive")
        payload = {"ingest": result.model_dump()}
        if args.prune_expired or args.max_age_days is not None:
            payload["prune"] = prune_expired_and_stale_jobs(
                db,
                prune_expired=args.prune_expired,
                max_age_days=args.max_age_days,
            )
        print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
