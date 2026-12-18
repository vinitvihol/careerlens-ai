"""Unit & integration tests for daily GitHub Actions cron readiness (scripts/ingest_jobs.py)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch
import uuid

import httpx2
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for p in (BACKEND_DIR, SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import ingest_jobs  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.models.application import Application  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.job import JobIngestResult  # noqa: E402
from app.services.job_ingestion_service import (  # noqa: E402
    _fetch_json_url,
    prune_expired_and_stale_jobs,
)


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict | None = None, headers: dict | None = None):
        self.status_code = status_code
        self._payload = payload or {}
        self.headers = headers or {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            req = httpx2.Request("GET", "https://example.com/api")
            resp = httpx2.Response(self.status_code, request=req)
            raise httpx2.HTTPStatusError(f"HTTP {self.status_code}", request=req, response=resp)

    def json(self) -> dict:
        return self._payload


class FetchJsonRetryTests(unittest.TestCase):
    def test_retries_on_429_and_503_then_succeeds(self) -> None:
        responses = [
            _FakeResponse(429, headers={"Retry-After": "1"}),
            _FakeResponse(503),
            _FakeResponse(200, payload={"jobs": [{"id": 1}]}),
        ]
        with (
            patch("app.services.job_ingestion_service.httpx2.get", side_effect=responses) as mock_get,
            patch("app.services.job_ingestion_service.time.sleep") as mock_sleep,
        ):
            data = _fetch_json_url("https://example.com/api", max_retries=3, backoff_seconds=0.5)
        self.assertEqual(data, {"jobs": [{"id": 1}]})
        self.assertEqual(mock_get.call_count, 3)
        self.assertEqual(mock_sleep.call_count, 2)

    def test_retries_on_timeout_then_succeeds(self) -> None:
        req = httpx2.Request("GET", "https://example.com/api")
        with (
            patch(
                "app.services.job_ingestion_service.httpx2.get",
                side_effect=[
                    httpx2.ReadTimeout("timed out", request=req),
                    _FakeResponse(200, payload={"ok": True}),
                ],
            ) as mock_get,
            patch("app.services.job_ingestion_service.time.sleep") as mock_sleep,
        ):
            data = _fetch_json_url("https://example.com/api", max_retries=3, backoff_seconds=0.25)
        self.assertEqual(data, {"ok": True})
        self.assertEqual(mock_get.call_count, 2)
        self.assertEqual(mock_sleep.call_count, 1)

    def test_non_retryable_404_does_not_retry(self) -> None:
        with (
            patch(
                "app.services.job_ingestion_service.httpx2.get",
                side_effect=[_FakeResponse(404)],
            ) as mock_get,
            patch("app.services.job_ingestion_service.time.sleep") as mock_sleep,
        ):
            with self.assertRaises(httpx2.HTTPStatusError):
                _fetch_json_url("https://example.com/api", max_retries=3)
        self.assertEqual(mock_get.call_count, 1)
        mock_sleep.assert_not_called()

    def test_exhausted_503_raises(self) -> None:
        with (
            patch(
                "app.services.job_ingestion_service.httpx2.get",
                side_effect=[_FakeResponse(503), _FakeResponse(503), _FakeResponse(503)],
            ) as mock_get,
            patch("app.services.job_ingestion_service.time.sleep") as mock_sleep,
        ):
            with self.assertRaises(httpx2.HTTPStatusError):
                _fetch_json_url("https://example.com/api", max_retries=3, backoff_seconds=0.1)
        self.assertEqual(mock_get.call_count, 3)
        self.assertEqual(mock_sleep.call_count, 2)


class IngestPartialFailureIsolationTests(unittest.TestCase):
    def test_partial_failure_continues_other_sources_and_runs_prune(self) -> None:
        db = MagicMock()
        with (
            patch.object(ingest_jobs, "fetch_jobicy_jobs", side_effect=RuntimeError("Jobicy down")),
            patch.object(
                ingest_jobs,
                "fetch_himalayas_jobs",
                return_value=([], {"source": "himalayas", "raw_fetched": 0, "accepted": 0}),
            ),
            patch.object(
                ingest_jobs,
                "fetch_remotive_jobs_with_stats",
                return_value=([], {"source": "remotive", "raw_fetched": 0, "accepted": 0}),
            ),
            patch.object(
                ingest_jobs,
                "ingest_job_records",
                return_value=JobIngestResult(
                    source_name="mock",
                    total_received=0,
                    inserted=0,
                    skipped_duplicates=0,
                    failed=0,
                ),
            ),
            patch.object(
                ingest_jobs,
                "prune_expired_and_stale_jobs",
                return_value={"deleted_count": 2},
            ) as mock_prune,
            patch.object(ingest_jobs, "compute_catalog_quality_report", return_value={"total_jobs": 378}),
            patch.object(ingest_jobs.time, "sleep"),
        ):
            summary, exit_code = ingest_jobs._run_jm3_stage1(
                db, prune_expired=True, max_age_days=60
            )
        self.assertEqual(exit_code, 0)
        self.assertEqual(len(summary["errors"]), 1)
        self.assertEqual(summary["errors"][0]["source"], "jobicy")
        self.assertEqual(len(summary["batches"]), 4)
        mock_prune.assert_called_once_with(db, prune_expired=True, max_age_days=60)
        db.rollback.assert_called_once()

    def test_all_sources_failing_returns_nonzero_and_skips_prune(self) -> None:
        db = MagicMock()
        with (
            patch.object(ingest_jobs, "fetch_jobicy_jobs", side_effect=RuntimeError("down")),
            patch.object(ingest_jobs, "fetch_himalayas_jobs", side_effect=RuntimeError("down")),
            patch.object(
                ingest_jobs, "fetch_remotive_jobs_with_stats", side_effect=RuntimeError("down")
            ),
            patch.object(ingest_jobs, "prune_expired_and_stale_jobs") as mock_prune,
            patch.object(ingest_jobs, "compute_catalog_quality_report", return_value={"total_jobs": 378}),
            patch.object(ingest_jobs.time, "sleep"),
        ):
            summary, exit_code = ingest_jobs._run_jm3_stage1(
                db, prune_expired=True, max_age_days=60
            )
        self.assertEqual(exit_code, 1)
        self.assertEqual(len(summary["errors"]), 5)
        self.assertTrue(summary["prune"]["skipped"])
        mock_prune.assert_not_called()


class PruneExpiredAndStalePostgresTests(unittest.TestCase):
    def setUp(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured in .env")
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")

    def tearDown(self) -> None:
        if hasattr(self, "db"):
            self.db.close()
        if hasattr(self, "transaction") and self.transaction.is_active:
            self.transaction.rollback()
        if hasattr(self, "connection"):
            self.connection.close()

    def test_prune_deletes_unreferenced_expired_and_stale_but_keeps_referenced(self) -> None:
        now = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
        user = User(
            email=f"prune_guard_{uuid.uuid4().hex[:8]}@example.com",
            hashed_password="x",
            full_name="Prune Guard",
        )
        self.db.add(user)
        self.db.flush()

        expired_job = Job(
            title="Expired Unapplied Role",
            company="CronTestCo",
            description="Test expired job",
            source_name="jobicy",
            external_id=f"exp-{uuid.uuid4().hex[:8]}",
            posted_at=now - timedelta(days=10),
            job_metadata={"expiry_date": (now - timedelta(days=1)).isoformat()},
        )
        stale_job = Job(
            title="Stale Unapplied Role",
            company="CronTestCo",
            description="Test stale job",
            source_name="remotive",
            external_id=f"stale-{uuid.uuid4().hex[:8]}",
            posted_at=now - timedelta(days=75),
            job_metadata={},
        )
        fresh_job = Job(
            title="Fresh Active Role",
            company="CronTestCo",
            description="Test fresh job",
            source_name="himalayas",
            external_id=f"fresh-{uuid.uuid4().hex[:8]}",
            posted_at=now - timedelta(days=5),
            job_metadata={"expiry_date": (now + timedelta(days=15)).isoformat()},
        )
        referenced_expired_job = Job(
            title="Expired Referenced Role",
            company="CronTestCo",
            description="Referenced by user application",
            source_name="jobicy",
            external_id=f"refexp-{uuid.uuid4().hex[:8]}",
            posted_at=now - timedelta(days=90),
            job_metadata={"expiry_date": (now - timedelta(days=5)).isoformat()},
        )
        self.db.add_all([expired_job, stale_job, fresh_job, referenced_expired_job])
        self.db.flush()

        app_row = Application(user_id=user.id, job_id=referenced_expired_job.id, status="applied")
        self.db.add(app_row)
        self.db.flush()

        summary = prune_expired_and_stale_jobs(
            self.db,
            prune_expired=True,
            max_age_days=60,
            now=now,
        )
        self.assertGreaterEqual(summary["expired_matched"], 2)
        self.assertGreaterEqual(summary["stale_matched"], 2)
        self.assertGreaterEqual(summary["skipped_referenced_by_applications"], 1)
        self.assertGreaterEqual(summary["deleted_count"], 2)

        self.assertIsNone(self.db.get(Job, expired_job.id))
        self.assertIsNone(self.db.get(Job, stale_job.id))
        self.assertIsNotNone(self.db.get(Job, fresh_job.id))
        self.assertIsNotNone(self.db.get(Job, referenced_expired_job.id))


if __name__ == "__main__":
    unittest.main()
