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
from app.schemas.job import JobProvenance  # noqa: E402
from app.services.job_ingestion_service import (  # noqa: E402
    JM3_PROCESSING_VERSION,
    audit_and_prune_nontech_stage_jobs,
    fetch_himalayas_jobs,
    fetch_remotive_jobs_with_stats,
    ingest_from_json_file,
    ingest_job_records,
    normalize_himalayas_item,
    normalize_jobicy_item,
    normalize_remotive_item,
    normalize_remotive_item_with_reason,
    reconcile_ingestion_batches,
    rollback_ingested_version,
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

    def test_jm3_stage1_provider_normalization_provenance_and_filtering(self) -> None:
        # 1. Jobicy tech vs non-tech filtering & explicit level preservation
        jobicy_tech, reason1 = normalize_jobicy_item(
            {
                "id": 9001,
                "url": "https://jobicy.com/jobs/9001-python-backend",
                "jobTitle": "Junior Python Backend Engineer",
                "companyName": "CloudBridge India",
                "jobIndustry": ["Software Engineering"],
                "jobTypeSlugs": ["full-time"],
                "jobLevel": "Entry-Level, Junior",
                "jobGeo": "India",
                "jobDescription": "<p>Build FastAPI microservices with Python and PostgreSQL.</p>",
                "pubDate": "2026-12-16T03:00:00+00:00",
            },
            tech_only=True,
        )
        self.assertIsNone(reason1)
        assert jobicy_tech is not None
        self.assertEqual(jobicy_tech["source_name"], "jobicy")
        self.assertEqual(jobicy_tech["experience_level"], "Entry")
        self.assertEqual(jobicy_tech["employment_type"], "full_time")
        prov_jic = JobProvenance.model_validate(jobicy_tech["job_metadata"]["provenance"])
        self.assertEqual(prov_jic.country, "India")
        self.assertEqual(prov_jic.job_category, "Software Engineering")
        self.assertEqual(prov_jic.data_origin, "real")
        self.assertTrue(prov_jic.commercial_use_permitted)

        non_tech_jobicy, reason2 = normalize_jobicy_item(
            {
                "id": 9002,
                "url": "https://jobicy.com/jobs/9002-legal-counsel",
                "jobTitle": "Corporate Legal Counsel",
                "companyName": "Example Legal",
                "jobIndustry": ["Legal & Compliance"],
                "jobGeo": "India",
                "jobDescription": "<p>Review commercial contracts.</p>",
            },
            tech_only=True,
        )
        self.assertIsNone(non_tech_jobicy)
        self.assertEqual(reason2, "non_tech")

        # 2. Himalayas normalization: mandatory applicationLink preserved, long location bounded, Unix timestamp parsed
        him_tech, reason3 = normalize_himalayas_item(
            {
                "title": "Machine Learning Engineer",
                "companyName": "VectorIndia",
                "applicationLink": "https://himalayas.app/companies/vectorindia/jobs/ml-eng?utm_source=api",
                "guid": "https://himalayas.app/companies/vectorindia/jobs/ml-eng",
                "employmentType": "Full Time",
                "seniority": ["Mid-level"],
                "locationRestrictions": ["India", "Singapore", "Germany", "UK", "France", "Canada"],
                "parentCategories": ["Data Science"],
                "categories": ["Machine-Learning-Engineer"],
                "description": "<p>Train NLP and PyTorch retrieval models.</p>",
                "pubDate": 1797413730,
            },
            tech_only=True,
        )
        self.assertIsNone(reason3)
        assert him_tech is not None
        self.assertEqual(
            him_tech["source_url"],
            "https://himalayas.app/companies/vectorindia/jobs/ml-eng?utm_source=api",
        )
        self.assertLessEqual(len(him_tech["location"] or ""), 255)
        self.assertEqual(him_tech["experience_level"], "Mid")
        prov_him = JobProvenance.model_validate(him_tech["job_metadata"]["provenance"])
        self.assertEqual(prov_him.country, "India")
        self.assertEqual(prov_him.job_category, "AI & Machine Learning")

        # 3. Remotive normalization: preserves null experience_level instead of fabricating
        rem_item = normalize_remotive_item(
            {
                "id": 777001,
                "url": "https://remotive.com/remote-jobs/software-dev/backend-777001",
                "title": "Backend Python Developer",
                "company_name": "RemoteCo",
                "category": "Software Development",
                "tags": ["Python", "PostgreSQL"],
                "job_type": "full_time",
                "publication_date": "2026-12-15T10:00:00",
                "candidate_required_location": "Worldwide",
                "description": "<p>FastAPI & Docker.</p>",
            }
        )
        assert rem_item is not None
        self.assertIsNone(rem_item["experience_level"])
        prov_rem = JobProvenance.model_validate(rem_item["job_metadata"]["provenance"])
        self.assertEqual(prov_rem.country, "Worldwide / Remote")

        # Persist batch into savepoint transaction and verify dedup on re-ingestion
        res1 = ingest_job_records(self.db, [jobicy_tech, him_tech, rem_item])
        self.assertEqual(res1.inserted, 3)
        res2 = ingest_job_records(self.db, [jobicy_tech, him_tech, rem_item])
        self.assertEqual(res2.inserted, 0)
        self.assertEqual(res2.skipped_duplicates, 3)

    def test_jm3_stage1_himalayas_target_truncation_and_reconciliation(self) -> None:
        def _make_item(idx: int) -> dict:
            return {
                "title": f"Backend Python Engineer {idx}",
                "companyName": f"TechCo {idx}",
                "applicationLink": f"https://himalayas.app/companies/techco-{idx}/jobs/role-{idx}",
                "guid": f"https://himalayas.app/companies/techco-{idx}/jobs/role-{idx}",
                "employmentType": "Full Time",
                "seniority": ["Mid-level"],
                "locationRestrictions": ["India"],
                "parentCategories": ["Engineering"],
                "categories": ["Backend-Engineer"],
                "description": "<p>Build FastAPI and PostgreSQL systems.</p>",
                "pubDate": 1797413730,
            }

        page1 = [_make_item(i) for i in range(1, 21)]
        # Page 2 has 20 items: first 2 duplicate page 1, remaining 18 are unique.
        # With target_count=26, page 1 yields 20, page 2 skips 2 dupes + accepts 6 -> leaves 12 truncated.
        page2 = [_make_item(1), _make_item(2)] + [_make_item(i) for i in range(21, 39)]

        with (
            patch(
                "app.services.job_ingestion_service._fetch_json_url",
                side_effect=[{"jobs": page1}, {"jobs": page2}],
            ),
            patch("app.services.job_ingestion_service.time.sleep", return_value=None),
        ):
            records, stats = fetch_himalayas_jobs(
                search_queries=[{"country": "IN", "q": "Software Engineer", "pages": 2}],
                target_count=26,
                tech_only=True,
            )

        self.assertEqual(len(records), 26)
        self.assertEqual(stats["raw_fetched"], 40)
        self.assertEqual(stats["within_batch_duplicates"], 2)
        self.assertEqual(stats["rejected_non_tech"], 0)
        self.assertEqual(stats["rejected_malformed"], 0)
        self.assertEqual(stats["truncated_by_target_limit"], 12)
        self.assertEqual(stats["accepted"], 26)

        ingest_res = ingest_job_records(self.db, records, default_source_name="himalayas")
        reconciled = reconcile_ingestion_batches(
            [{"fetch_stats": stats, "ingest": ingest_res.model_dump()}]
        )
        self.assertTrue(reconciled["overall"]["reconciled"])
        self.assertEqual(reconciled["overall"]["unaccounted_delta"], 0)
        self.assertEqual(reconciled["overall"]["accounted_total"], 40)
        self.assertEqual(reconciled["by_source"]["himalayas"]["truncated_by_target_limit"], 12)

    def test_jm3_stage1_rollback_preserves_baseline_jobs(self) -> None:
        from sqlalchemy import select

        baseline_count_before = self.db.query(Job).count()

        # Seed one baseline-style untagged job and two tagged rollback-test jobs inside the test savepoint
        batch_res = ingest_job_records(
            self.db,
            [
                {
                    "title": "Legacy Baseline Engineer",
                    "company": "BaselineCo",
                    "location": "Remote",
                    "description": "Legacy job without provenance tag.",
                    "required_skills": ["Python"],
                    "source_url": "https://remotive.com/remote-jobs/software-dev/legacy-baseline-1",
                    "source_name": "remotive",
                    "external_id": "legacy-rollback-test-1",
                    "job_metadata": {"category": "Software Development"},
                },
                {
                    "title": "Tagged Stage Job A",
                    "company": "StageCo A",
                    "location": "India",
                    "description": "Tagged job A.",
                    "required_skills": [],
                    "source_url": "https://himalayas.app/companies/stageco-a/jobs/a",
                    "source_name": "himalayas",
                    "external_id": "stage-rollback-test-a",
                    "job_metadata": {
                        "provenance": {"processing_version": "jm3-rollback-test-v1"}
                    },
                },
                {
                    "title": "Tagged Stage Job B",
                    "company": "StageCo B",
                    "location": "India",
                    "description": "Tagged job B.",
                    "required_skills": [],
                    "source_url": "https://jobicy.com/jobs/stage-rollback-test-b",
                    "source_name": "jobicy",
                    "external_id": "stage-rollback-test-b",
                    "job_metadata": {
                        "provenance": {"processing_version": "jm3-rollback-test-v1"}
                    },
                },
            ],
        )
        self.assertEqual(batch_res.inserted, 3)

        preview = rollback_ingested_version(
            self.db, processing_version="jm3-rollback-test-v1", dry_run=True
        )
        self.assertTrue(preview["dry_run"])
        self.assertEqual(preview["before_count"], baseline_count_before + 3)
        self.assertEqual(preview["matching_stage_count"], 2)
        self.assertEqual(preview["remaining_baseline_count"], baseline_count_before + 1)
        self.assertEqual(preview["deleted_count"], 0)

        executed = rollback_ingested_version(
            self.db, processing_version="jm3-rollback-test-v1", dry_run=False
        )
        self.assertFalse(executed["dry_run"])
        self.assertEqual(executed["deleted_count"], 2)
        self.assertEqual(self.db.query(Job).count(), baseline_count_before + 1)

        surviving_baseline = self.db.scalar(
            select(Job).where(Job.external_id == "legacy-rollback-test-1")
        )
        self.assertIsNotNone(surviving_baseline)

        # Also verify real JM3_PROCESSING_VERSION constant is importable for CLI dry-run
        self.assertEqual(JM3_PROCESSING_VERSION, "jm3-stage1-v1")

    def test_jm3_stage1_consistent_nontech_filtering_across_all_providers(self) -> None:
        # 1. Remotive: "Inside Sales Contractor" (Sales category) must be rejected when tech_only=True
        rem_nontech, rem_reason = normalize_remotive_item_with_reason(
            {
                "id": 2086540,
                "url": "https://remotive.com/remote-jobs/sales/inside-sales-contractor-2086540",
                "title": "Inside Sales Contractor",
                "company_name": "Credit Wellness, LLC",
                "category": "Sales",
                "tags": [],
                "job_type": "contractor",
                "publication_date": "2026-12-16T00:00:00",
                "candidate_required_location": "USA",
                "description": "<p>Outbound calls and software CRM usage.</p>",
            },
            tech_only=True,
        )
        self.assertIsNone(rem_nontech)
        self.assertEqual(rem_reason, "non_tech")

        # 2. Jobicy: "Graduate HR Generalist - APAC" with "HR & Recruiting" must NOT match substring "it" in "recruiting"
        jic_hr, jic_hr_reason = normalize_jobicy_item(
            {
                "id": 9101,
                "url": "https://jobicy.com/jobs/9101-hr-generalist",
                "jobTitle": "Graduate HR Generalist - APAC",
                "companyName": "Canonical",
                "jobIndustry": ["HR & Recruiting"],
                "jobGeo": "APAC",
                "jobDescription": "<p>Canonical builds software, public cloud, AI and engineering platforms.</p>",
            },
            tech_only=True,
        )
        self.assertIsNone(jic_hr)
        self.assertEqual(jic_hr_reason, "non_tech")

        # 3. Jobicy: Audio Transcription Rater categorized under Data Science & Analytics must be rejected
        jic_rater, jic_rater_reason = normalize_jobicy_item(
            {
                "id": 9102,
                "url": "https://jobicy.com/jobs/9102-transcription-rater",
                "jobTitle": "Andromeda Delta - Audio Transcription Rater V2 - Spanish (Spain)",
                "companyName": "Welo Global",
                "jobIndustry": ["Data Science & Analytics"],
                "jobGeo": "Spain",
                "jobDescription": "<p>Listen to audio clips and verify transcriptions.</p>",
            },
            tech_only=True,
        )
        self.assertIsNone(jic_rater)
        self.assertEqual(jic_rater_reason, "non_tech")

        # 4. Himalayas: Inside Sales / HR Generalist rejected even with tech company boilerplate
        him_hr, him_hr_reason = normalize_himalayas_item(
            {
                "title": "HR Generalist",
                "companyName": "TechOrg",
                "applicationLink": "https://himalayas.app/companies/techorg/jobs/hr-generalist",
                "guid": "https://himalayas.app/companies/techorg/jobs/hr-generalist",
                "parentCategories": ["People"],
                "categories": ["HR"],
                "description": "<p>Support engineering and DevOps teams.</p>",
            },
            tech_only=True,
        )
        self.assertIsNone(him_hr)
        self.assertEqual(him_hr_reason, "non_tech")

        # 5. Remotive fetch_remotive_jobs_with_stats tracks rejected_non_tech and reconciles cleanly
        mock_remotive_payload = {
            "jobs": [
                {
                    "id": 2086540,
                    "url": "https://remotive.com/remote-jobs/sales/inside-sales-contractor-2086540",
                    "title": "Inside Sales Contractor",
                    "company_name": "Credit Wellness, LLC",
                    "category": "Sales",
                    "description": "<p>Sales quota role.</p>",
                },
                {
                    "id": 888001,
                    "url": "https://remotive.com/remote-jobs/software-dev/python-dev-888001",
                    "title": "Python Backend Developer",
                    "company_name": "CodeCo",
                    "category": "Software Development",
                    "tags": ["Python", "FastAPI"],
                    "description": "<p>Build APIs in Python and FastAPI.</p>",
                },
            ]
        }
        with patch(
            "app.services.job_ingestion_service._fetch_json_url",
            return_value=mock_remotive_payload,
        ):
            rem_records, rem_stats = fetch_remotive_jobs_with_stats(
                limit=50, category="software-dev", tech_only=True
            )
        self.assertEqual(len(rem_records), 1)
        self.assertEqual(rem_stats["raw_fetched"], 2)
        self.assertEqual(rem_stats["rejected_non_tech"], 1)
        self.assertEqual(rem_stats["accepted"], 1)

        rem_ingest = ingest_job_records(self.db, rem_records, default_source_name="remotive")
        rec = reconcile_ingestion_batches(
            [{"fetch_stats": rem_stats, "ingest": rem_ingest.model_dump()}]
        )
        self.assertTrue(rec["overall"]["reconciled"])
        self.assertEqual(rec["overall"]["unaccounted_delta"], 0)

        # 6. Audit & prune only targets tagged Stage records, leaving baseline Non-Tech rows untouched
        prune_seed = ingest_job_records(
            self.db,
            [
                {
                    "title": "Inside Sales Contractor",
                    "company": "Test Stage Sales",
                    "location": "USA",
                    "description": "Sales contractor role.",
                    "source_url": "https://remotive.com/remote-jobs/sales/test-prune-stage",
                    "source_name": "remotive",
                    "external_id": "test-prune-stage-1",
                    "job_metadata": {
                        "category": "Sales",
                        "provenance": {"processing_version": "jm3-prune-test-v1"},
                    },
                },
                {
                    "title": "Freelance Writer",
                    "company": "Test Baseline Writer",
                    "location": "USA",
                    "description": "Legacy non-tech baseline job.",
                    "source_url": "https://remotive.com/remote-jobs/writing/test-prune-baseline",
                    "source_name": "remotive",
                    "external_id": "test-prune-baseline-1",
                    "job_metadata": {"category": "Writing"},
                },
            ],
        )
        self.assertEqual(prune_seed.inserted, 2)
        prune_res = audit_and_prune_nontech_stage_jobs(
            self.db, processing_version="jm3-prune-test-v1", dry_run=False
        )
        self.assertEqual(prune_res["nontech_candidates_found"], 1)
        self.assertEqual(prune_res["deleted_count"], 1)

        from sqlalchemy import select

        self.assertIsNotNone(
            self.db.scalar(select(Job).where(Job.external_id == "test-prune-baseline-1"))
        )


if __name__ == "__main__":
    unittest.main()
