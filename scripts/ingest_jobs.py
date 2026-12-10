"""Manual CLI entrypoint for ingesting jobs from a structured JSON file or Remotive API."""

import argparse
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import SessionLocal  # noqa: E402
from app.services.job_ingestion_service import (  # noqa: E402
    fetch_remotive_jobs,
    ingest_from_json_file,
    ingest_job_records,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest jobs into CareerLens AI.")
    parser.add_argument("--file", type=Path, help="Path to a structured JSON job dataset.")
    parser.add_argument(
        "--remotive",
        action="store_true",
        help="Fetch public remote jobs from Remotive's API.",
    )
    parser.add_argument("--limit", type=int, default=25, help="Max Remotive jobs to fetch.")
    args = parser.parse_args()

    if SessionLocal is None:
        print("Error: DATABASE_URL is not configured.", file=sys.stderr)
        return 1

    if not args.file and not args.remotive:
        parser.print_help()
        return 1

    with SessionLocal() as db:
        if args.file:
            result = ingest_from_json_file(db, args.file)
        else:
            records = fetch_remotive_jobs(limit=args.limit)
            result = ingest_job_records(db, records, default_source_name="remotive")

    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
