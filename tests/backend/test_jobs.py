from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

# Ensure backend/ is importable when running tests from repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.application import Application  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.job_ingestion_service import (  # noqa: E402
    ingest_from_json_file,
    ingest_job_records,
)


class JobDiscoveryApiTests(unittest.TestCase):
    """Integration tests for job ingestion, discovery, filtering, pagination, and safety."""

    def setUp(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured in .env")

        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        if hasattr(self, "db"):
            self.db.close()
        if hasattr(self, "transaction") and self.transaction.is_active:
            self.transaction.rollback()
        if hasattr(self, "connection"):
            self.connection.close()

    def _seed_sample_jobs(self) -> list[dict]:
        records = [
            {
                "title": "Senior Backend Engineer",
                "company": "Northstar TestCo",
                "location": "Remote - US",
                "description": "Build scalable FastAPI and PostgreSQL careerlens_microservices.",
                "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "SkillAlpha"],
                "source_url": "https://example.com/jobs/101",
                "source_name": "partner_feed",
                "external_id": "ext-101",
                "employment_type": "full_time",
                "experience_level": "senior",
                "posted_at": datetime(2099, 12, 5, 12, 0, tzinfo=timezone.utc).isoformat(),
                "job_metadata": {"remote": True},
            },
            {
                "title": "Machine Learning Engineer",
                "company": "Aether TestCo",
                "location": "London, UK",
                "description": "Train NLP models using PyTorch and Scikit-learn.",
                "required_skills": ["Python", "PyTorch", "Scikit-learn"],
                "source_url": "https://example.com/jobs/102",
                "source_name": "partner_feed",
                "external_id": "ext-102",
                "employment_type": "full_time",
                "experience_level": "mid",
                "posted_at": datetime(2099, 12, 8, 9, 0, tzinfo=timezone.utc).isoformat(),
            },
            {
                "title": "Frontend TypeScript Engineer",
                "company": "Meridian TestCo",
                "location": "Remote - Europe",
                "description": "Build Next.js and React interfaces with JavaScript/TypeScript.",
                "required_skills": ["TypeScript", "JavaScript", "React", "Next.js"],
                "source_url": "https://example.com/jobs/103",
                "source_name": "partner_feed",
                "external_id": "ext-103",
                "employment_type": "contract",
                "experience_level": "mid",
                "posted_at": datetime(2099, 12, 1, 8, 0, tzinfo=timezone.utc).isoformat(),
            },
        ]
        result = ingest_job_records(self.db, records)
        self.assertEqual(result.inserted, 3)
        self.assertEqual(result.skipped_duplicates, 0)
        self.assertEqual(result.failed, 0)
        return records

    def test_ingestion_deduplication_malformed_and_json_file(self) -> None:
        self._seed_sample_jobs()

        # Re-ingesting same external_id + normalized duplicate without external_id + malformed records
        second_batch = [
            {
                "title": "Senior Backend Engineer",
                "company": "Northstar Labs",
                "location": "Remote - US",
                "description": "Duplicate by external_id",
                "source_name": "partner_feed",
                "external_id": "ext-101",
            },
            {
                "title": "  senior backend engineer ",
                "company": "northstar testco",
                "location": "remote - us",
                "description": "Duplicate by normalized dedup_key",
                "source_url": "https://example.com/jobs/101",
                "source_name": "other_feed",
            },
            {
                "title": "",
                "company": "Broken Co",
                "description": "Invalid blank title",
                "source_name": "other_feed",
            },
            {
                "title": "Bad URL Role",
                "company": "Broken Co",
                "description": "Unsafe javascript URL",
                "source_url": "javascript:alert(1)",
                "source_name": "other_feed",
            },
        ]
        res = ingest_job_records(self.db, second_batch)
        self.assertEqual(res.inserted, 0)
        self.assertEqual(res.skipped_duplicates, 2)
        self.assertEqual(res.failed, 2)

        # Structured JSON file ingestion
        with tempfile.TemporaryDirectory() as tmp:
            dataset = Path(tmp) / "jobs.json"
            dataset.write_text(
                json.dumps(
                    [
                        {
                            "title": "Data Engineer",
                            "company": "DataFlow Inc",
                            "location": "Toronto",
                            "description": "Maintain PostgreSQL pipelines.",
                            "required_skills": ["Python", "SQL", "PostgreSQL"],
                            "source_url": "https://example.com/jobs/201",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            file_res = ingest_from_json_file(self.db, dataset)
            self.assertEqual(file_res.inserted, 1)

    def test_list_get_and_privacy_of_public_endpoints(self) -> None:
        baseline = self.client.get("/api/jobs", params={"limit": 1}).json()["total"]
        self._seed_sample_jobs()

        list_resp = self.client.get("/api/jobs", params={"limit": 50})
        self.assertEqual(list_resp.status_code, 200)
        body = list_resp.json()
        self.assertEqual(body["total"], baseline + 3)
        self.assertGreaterEqual(len(body["items"]), 3)

        first_job = body["items"][0]
        self.assertNotIn("dedup_key", first_job)
        self.assertNotIn("applications", first_job)

        detail_resp = self.client.get(f"/api/jobs/{first_job['id']}")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(detail_resp.json()["id"], first_job["id"])

        not_found = self.client.get(f"/api/jobs/{uuid.uuid4()}")
        self.assertEqual(not_found.status_code, 404)

    def test_search_and_filters(self) -> None:
        self._seed_sample_jobs()

        # Keyword search
        kw = self.client.get("/api/jobs/search", params={"q": "careerlens_microservices"})
        self.assertEqual(kw.status_code, 200)
        self.assertEqual(kw.json()["total"], 1)
        self.assertEqual(kw.json()["items"][0]["company"], "Northstar TestCo")

        # Title, company, location, experience filters
        by_company = self.client.get("/api/jobs/search", params={"company": "aether testco"})
        self.assertEqual(by_company.json()["total"], 1)

        by_location = self.client.get(
            "/api/jobs/search",
            params={"company": "TestCo", "location": "remote"},
        )
        self.assertEqual(by_location.json()["total"], 2)

        by_exp = self.client.get(
            "/api/jobs/search",
            params={"company": "TestCo", "experience_level": "mid"},
        )
        self.assertEqual(by_exp.json()["total"], 2)

        # Exact skill filter: "Java" must NOT match "JavaScript"
        java_res = self.client.get(
            "/api/jobs/search",
            params={"company": "TestCo", "skills": "Java"},
        )
        self.assertEqual(java_res.json()["total"], 0)

        py_pg_res = self.client.get(
            "/api/jobs/search",
            params={"company": "TestCo", "skills": "Python,PostgreSQL"},
        )
        self.assertEqual(py_pg_res.json()["total"], 1)
        self.assertEqual(py_pg_res.json()["items"][0]["title"], "Senior Backend Engineer")

    def test_pagination_sorting_and_empty_results(self) -> None:
        self._seed_sample_jobs()

        # Sort by posted_at desc (default): Aether TestCo (Dec 8 2099) first
        desc_resp = self.client.get(
            "/api/jobs",
            params={"company": "TestCo", "sort_by": "posted_at", "sort_order": "desc"},
        )
        self.assertEqual(desc_resp.json()["items"][0]["company"], "Aether TestCo")

        # Sort by title asc with pagination
        page1 = self.client.get(
            "/api/jobs",
            params={"company": "TestCo", "sort_by": "title", "sort_order": "asc", "limit": 2, "offset": 0},
        )
        page2 = self.client.get(
            "/api/jobs",
            params={"company": "TestCo", "sort_by": "title", "sort_order": "asc", "limit": 2, "offset": 2},
        )
        self.assertEqual(page1.json()["total"], 3)
        self.assertEqual(len(page1.json()["items"]), 2)
        self.assertEqual(len(page2.json()["items"]), 1)

        # Empty results
        empty_resp = self.client.get("/api/jobs/search", params={"q": "nonexistent_role_xyz"})
        self.assertEqual(empty_resp.status_code, 200)
        self.assertEqual(empty_resp.json()["total"], 0)
        self.assertEqual(empty_resp.json()["items"], [])

    def test_invalid_inputs_and_db_failure_handling(self) -> None:
        self.assertEqual(self.client.get("/api/jobs", params={"limit": 0}).status_code, 422)
        self.assertEqual(self.client.get("/api/jobs", params={"limit": 101}).status_code, 422)
        self.assertEqual(self.client.get("/api/jobs", params={"offset": -1}).status_code, 422)
        self.assertEqual(self.client.get("/api/jobs", params={"sort_by": "salary"}).status_code, 422)
        self.assertEqual(self.client.get("/api/jobs/not-a-uuid").status_code, 422)

        with patch.object(self.db, "scalar", side_effect=SQLAlchemyError("Simulated DB error")):
            err_resp = self.client.get("/api/jobs")
        self.assertEqual(err_resp.status_code, 500)
        self.assertNotIn("Simulated DB error", err_resp.text)

    def test_existing_application_relationship_preserved(self) -> None:
        self._seed_sample_jobs()
        job = self.db.query(Job).filter(Job.external_id == "ext-101").one()

        user = User(
            email="applicant@example.com",
            hashed_password="$2b$12$examplehashedpassword",
        )
        self.db.add(user)
        self.db.flush()

        application = Application(user_id=user.id, job_id=job.id, status="saved")
        self.db.add(application)
        self.db.flush()
        self.db.refresh(job)

        self.assertEqual(len(job.applications), 1)
        self.assertEqual(job.applications[0].user_id, user.id)


if __name__ == "__main__":
    unittest.main()
