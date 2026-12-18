from pathlib import Path
import secrets
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

# Ensure backend/ is importable when running tests from repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.services.matching.bm25_matcher import compute_bm25_scores  # noqa: E402
from app.services.matching.config import DEFAULT_EMBEDDING_MODEL  # noqa: E402
from app.services.matching.scoring import compute_hybrid_score  # noqa: E402
from app.services.matching.semantic_matcher import (  # noqa: E402
    SemanticMatcher,
    reset_semantic_matcher,
)
from app.services.matching.skill_intelligence import (  # noqa: E402
    compare_skills,
    extract_job_skill_requirements,
    extract_resume_skills,
    normalize_skill_list,
    normalize_skill_name,
)
from app.services.matching.text_preprocessing import clean_job_text  # noqa: E402


def _build_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def _build_blank_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


class SkillIntelligenceUnitTests(unittest.TestCase):
    """Tests for deterministic skill alias normalization and non-equivalence."""

    def test_alias_canonicalization_and_deduplication(self) -> None:
        self.assertEqual(normalize_skill_name("JS"), "JavaScript")
        self.assertEqual(normalize_skill_name("postgres"), "PostgreSQL")
        self.assertEqual(normalize_skill_name("ML"), "Machine Learning")
        self.assertEqual(normalize_skill_name("NLP"), "Natural Language Processing")
        self.assertEqual(normalize_skill_name("k8s"), "Kubernetes")
        self.assertEqual(normalize_skill_name("Fast API"), "FastAPI")
        self.assertEqual(normalize_skill_name("REST"), "REST API")

        deduped = normalize_skill_list(
            ["js", "JavaScript", "Postgres", "PostgreSQL", "CustomInternalTool"]
        )
        self.assertEqual(deduped, ["JavaScript", "PostgreSQL", "CustomInternalTool"])

    def test_strict_non_equivalence_protection(self) -> None:
        # JavaScript must NEVER satisfy Java; C must NEVER satisfy C++/C#; React != React Native
        resume_skills = extract_resume_skills(
            "Built frontend UIs in JavaScript, React, and C++.",
            {"technical_skills": ["JS", "React", "C++"]},
        )
        self.assertIn("JavaScript", resume_skills)
        self.assertIn("React", resume_skills)
        self.assertIn("C++", resume_skills)
        self.assertNotIn("Java", resume_skills)
        self.assertNotIn("C", resume_skills)
        self.assertNotIn("C#", resume_skills)
        self.assertNotIn("React Native", resume_skills)

        job_profile = extract_job_skill_requirements(
            ["Java", "C#", "React Native"],
            "Required: Java, C#, React Native.",
        )
        comparison = compare_skills(resume_skills, job_profile)
        self.assertEqual(comparison.matched_required, [])
        self.assertEqual(comparison.missing_required, ["Java", "C#", "React Native"])
        self.assertEqual(comparison.skill_score, 0.0)

    def test_required_vs_preferred_skill_separation_and_html_cleaning(self) -> None:
        raw_html = (
            "<h3>Requirements</h3><ul><li>Python, FastAPI, Postgres</li></ul>"
            "<h3>Nice to Have</h3><ul><li>Docker and Redis</li></ul>"
        )
        cleaned = clean_job_text(raw_html)
        profile = extract_job_skill_requirements(
            ["Python", "FastAPI", "PostgreSQL"], cleaned
        )
        self.assertEqual(profile.required_skills, ["Python", "FastAPI", "PostgreSQL"])
        self.assertEqual(profile.preferred_skills, ["Docker", "Redis"])
        self.assertEqual(profile.required_skills_source, "structured_field")

        comparison = compare_skills(["Python", "FastAPI", "PostgreSQL"], profile)
        self.assertEqual(comparison.matched_required, ["Python", "FastAPI", "PostgreSQL"])
        self.assertEqual(comparison.missing_preferred, ["Docker", "Redis"])
        self.assertEqual(comparison.required_coverage, 1.0)
        self.assertEqual(comparison.preferred_coverage, 0.0)
        self.assertEqual(comparison.skill_score, 0.8)


class BM25AndScoringUnitTests(unittest.TestCase):
    """Tests for BM25S keyword relevance, fallback engine, and dynamic weight re-normalization."""

    def test_bm25s_and_fallback_rank_relevant_document_first(self) -> None:
        corpus = [
            "Senior Python FastAPI PostgreSQL backend engineer building REST APIs",
            "Patient care advocate managing healthcare insurance scheduling",
            "",
        ]
        query = "Python FastAPI PostgreSQL backend REST API developer"

        bm25s_res = compute_bm25_scores(query, corpus)
        self.assertEqual(bm25s_res.engine, "bm25s")
        self.assertGreater(bm25s_res.scores[0], bm25s_res.scores[1])
        self.assertEqual(bm25s_res.scores[2], 0.0)

        with patch.dict(sys.modules, {"bm25s": None}):
            fallback_res = compute_bm25_scores(query, corpus)
        self.assertEqual(fallback_res.engine, "okapi_bm25_fallback")
        self.assertGreater(fallback_res.scores[0], fallback_res.scores[1])
        self.assertEqual(fallback_res.scores[2], 0.0)

    def test_dynamic_weight_renormalization_in_degraded_mode(self) -> None:
        profile = extract_job_skill_requirements(["Python", "PostgreSQL"], "")
        skill_res = compare_skills(["Python", "PostgreSQL"], profile)
        hybrid = compute_hybrid_score(
            skill_result=skill_res,
            job_profile=profile,
            semantic_score=None,
            keyword_score=0.5,
            has_resume_signal=True,
            has_resume_skills=True,
            has_job_signal=True,
            job_experience_level=None,
            degraded_mode=True,
            degraded_reason="Semantic model unavailable.",
        )
        self.assertEqual(hybrid.active_components, ["skill", "keyword"])
        self.assertIsNone(hybrid.semantic_score)
        self.assertAlmostEqual(hybrid.effective_weights.skill, 0.7692, places=3)
        self.assertAlmostEqual(hybrid.effective_weights.keyword, 0.2308, places=3)
        self.assertEqual(hybrid.effective_weights.semantic, 0.0)
        # 0.76923 * 100 + 0.23077 * 50 = 88.5
        self.assertAlmostEqual(hybrid.overall_score or 0.0, 88.5, places=1)
        self.assertFalse(hybrid.data_completeness.has_experience_level)

    def test_insufficient_signal_returns_null_score(self) -> None:
        profile = extract_job_skill_requirements([], "")
        skill_res = compare_skills([], profile)
        hybrid = compute_hybrid_score(
            skill_result=skill_res,
            job_profile=profile,
            semantic_score=None,
            keyword_score=None,
            has_resume_signal=False,
            has_resume_skills=False,
            has_job_signal=False,
            job_experience_level=None,
            degraded_mode=True,
            degraded_reason="No signals.",
        )
        self.assertIsNone(hybrid.overall_score)
        self.assertEqual(hybrid.active_components, [])


class SemanticMatcherUnitTests(unittest.TestCase):
    """Tests for lazy loading, job cache invalidation, degraded fallback, and real CPU MiniLM."""

    def test_lazy_init_and_degraded_failure_handling(self) -> None:
        matcher = SemanticMatcher(
            model_name="nonexistent/invalid-model-xyz",
            enabled=True,
            local_files_only=True,
        )
        self.assertEqual(matcher.state, "not_loaded")

        result = matcher.score_jobs(
            "Python FastAPI developer",
            [("job-1", "Senior Python Backend Engineer")],
        )
        self.assertFalse(result.available)
        self.assertEqual(result.state, "unavailable")
        self.assertIsNone(result.scores["job-1"])
        self.assertIsNotNone(result.degraded_reason)

    def test_real_minilm_cpu_inference_and_job_cache_privacy(self) -> None:
        matcher = SemanticMatcher(
            model_name=DEFAULT_EMBEDDING_MODEL,
            enabled=True,
            local_files_only=False,
            max_cache_size=10,
        )
        jobs = [
            ("job_py", "Senior Python FastAPI PostgreSQL backend engineer"),
            ("job_nurse", "Healthcare patient care advocate and insurance specialist"),
        ]
        res1 = matcher.score_jobs(
            "Backend engineer building REST APIs with Python, FastAPI, and PostgreSQL.",
            jobs,
        )
        self.assertTrue(res1.available)
        self.assertEqual(matcher.state, "ready")
        self.assertGreater(res1.scores["job_py"] or 0.0, res1.scores["job_nurse"] or 0.0)
        # Only the 2 public jobs may live in _job_cache (never the private resume)
        self.assertEqual(matcher.get_health_snapshot()["cached_job_embeddings"], 2)

        # Updating a job's text must invalidate its previous hash entry without bloating cache
        res2 = matcher.score_jobs(
            "Backend engineer building REST APIs with Python, FastAPI, and PostgreSQL.",
            [("job_py", "Senior Python Django PostgreSQL platform engineer"), jobs[1]],
        )
        self.assertTrue(res2.available)
        self.assertEqual(matcher.get_health_snapshot()["cached_job_embeddings"], 2)


class MatchingApiIntegrationTests(unittest.TestCase):
    """End-to-end API tests for /api/matching/health, /api/matches, and /api/matches/{job_id}."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.test_secret = secrets.token_urlsafe(32)

    def setUp(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured in .env")

        reset_semantic_matcher()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.upload_dir = Path(self.temp_dir.name)
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        self.test_settings = Settings(
            JWT_SECRET_KEY=self.test_secret,
            JWT_ALGORITHM="HS256",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30,
            RESUME_UPLOAD_DIR=str(self.upload_dir),
            MAX_RESUME_FILE_SIZE_BYTES=512 * 1024,
            MATCHING_SEMANTIC_ENABLED=True,
            MATCHING_EMBEDDING_MODEL=DEFAULT_EMBEDDING_MODEL,
        )

        def override_get_db():
            yield self.db

        def override_get_settings() -> Settings:
            return self.test_settings

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = override_get_settings
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        reset_semantic_matcher()
        if hasattr(self, "db"):
            self.db.close()
        if hasattr(self, "transaction") and self.transaction.is_active:
            self.transaction.rollback()
        if hasattr(self, "connection"):
            self.connection.close()
        if hasattr(self, "temp_dir"):
            self.temp_dir.cleanup()

    def _register_and_get_headers(self, email: str) -> dict[str, str]:
        resp = self.client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": "MatchPass!2026",
                "full_name": "Match Test User",
            },
        )
        self.assertEqual(resp.status_code, 201)
        return {"Authorization": f"Bearer {resp.json()['access_token']}"}

    def _upload_resume(self, headers: dict[str, str], text: str) -> str:
        pdf_bytes = _build_pdf_bytes(text)
        resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("candidate_resume.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(resp.status_code, 201)
        return resp.json()["id"]

    def test_matching_health_does_not_load_model_at_startup(self) -> None:
        resp = self.client.get("/api/matching/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "operational")
        self.assertEqual(data["semantic_state"], "not_loaded")
        self.assertFalse(data["semantic_ready"])
        self.assertTrue(data["skill_engine_ready"])
        self.assertEqual(data["keyword_engine"], "bm25s")
        self.assertEqual(data["default_weights"]["skill"], 0.5)

    def test_requires_auth_and_enforces_resume_ownership(self) -> None:
        random_id = str(uuid.uuid4())
        unauth = self.client.get(f"/api/matches?resume_id={random_id}")
        self.assertEqual(unauth.status_code, 401)

        alice_headers = self._register_and_get_headers("alice.match@example.com")
        bob_headers = self._register_and_get_headers("bob.match@example.com")
        alice_resume_id = self._upload_resume(
            alice_headers,
            "Alice\nTechnical Skills\nPython, FastAPI, PostgreSQL",
        )

        # Bob must receive 404 when trying to match using Alice's resume_id
        cross_list = self.client.get(
            f"/api/matches?resume_id={alice_resume_id}",
            headers=bob_headers,
        )
        self.assertEqual(cross_list.status_code, 404)

    def test_failed_resume_returns_422_and_missing_job_returns_404(self) -> None:
        headers = self._register_and_get_headers("scanned.match@example.com")
        blank_pdf = _build_blank_pdf_bytes()
        upload_resp = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("scanned.pdf", blank_pdf, "application/pdf")},
        )
        self.assertEqual(upload_resp.status_code, 201)
        self.assertEqual(upload_resp.json()["processing_status"], "failed")

        failed_match = self.client.get(
            f"/api/matches?resume_id={upload_resp.json()['id']}",
            headers=headers,
        )
        self.assertEqual(failed_match.status_code, 422)

        good_id = self._upload_resume(
            headers,
            "Candidate\nTechnical Skills\nPython, PostgreSQL",
        )
        missing_job = self.client.get(
            f"/api/matches/{uuid.uuid4()}?resume_id={good_id}&include_semantic=false",
            headers=headers,
        )
        self.assertEqual(missing_job.status_code, 404)

    def test_end_to_end_hybrid_and_degraded_matching_with_postgresql(self) -> None:
        # Insert two controlled benchmark jobs inside the savepoint transaction
        job_py = Job(
            title="JM1 Python FastAPI Engineer",
            company="Alpha Cloud",
            location="Remote",
            description=(
                "<h4>Requirements</h4><ul><li>Python, FastAPI, PostgreSQL, Docker</li></ul>"
                "<h4>Nice to Have</h4><ul><li>Redis</li></ul>"
            ),
            required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
            employment_type="full_time",
            experience_level="Mid",
            source_name="test_fixture",
            source_url="https://example.com/jobs/jm1-python",
            dedup_key=f"test-jm1-py-{uuid.uuid4()}",
        )
        job_acct = Job(
            title="JM1 Senior Staff Accountant",
            company="Ledger Corp",
            location="Remote",
            description="<p>GAAP accounting, Excel reconciliations, and bookkeeping.</p>",
            required_skills=["Accounting", "Bookkeeping", "Excel"],
            employment_type="full_time",
            experience_level="Senior",
            source_name="test_fixture",
            source_url="https://example.com/jobs/jm1-acct",
            dedup_key=f"test-jm1-acct-{uuid.uuid4()}",
        )
        self.db.add_all([job_py, job_acct])
        self.db.flush()

        headers = self._register_and_get_headers("hybrid.match@example.com")
        resume_id = self._upload_resume(
            headers,
            "\n".join(
                [
                    "Dev Candidate",
                    "Professional Summary",
                    "Backend developer building Python FastAPI microservices backed by Postgres and Docker.",
                    "Technical Skills",
                    "Python, FastAPI, Postgres, Docker",
                ]
            ),
        )

        # 1. Full hybrid mode filtered to "JM1" fixture jobs
        full_resp = self.client.get(
            f"/api/matches?resume_id={resume_id}&q=JM1&limit=10",
            headers=headers,
        )
        self.assertEqual(full_resp.status_code, 200)
        full_data = full_resp.json()
        self.assertFalse(full_data["degraded_mode"])
        self.assertEqual(full_data["semantic_state"], "ready")
        self.assertEqual(full_data["total"], 2)
        self.assertEqual(full_data["items"][0]["job"]["id"], str(job_py.id))
        self.assertGreater(
            full_data["items"][0]["overall_score"],
            full_data["items"][1]["overall_score"],
        )
        self.assertEqual(
            full_data["items"][0]["skills"]["matched_required"],
            ["Python", "FastAPI", "PostgreSQL", "Docker"],
        )

        # 2. Single-job match detail consistency
        detail_resp = self.client.get(
            f"/api/matches/{job_py.id}?resume_id={resume_id}",
            headers=headers,
        )
        self.assertEqual(detail_resp.status_code, 200)
        detail = detail_resp.json()
        self.assertEqual(detail["job_preferred_skills"], ["Redis"])
        self.assertEqual(
            detail["match"]["overall_score"],
            full_data["items"][0]["overall_score"],
        )

        # 3. Degraded mode (include_semantic=false)
        degraded_resp = self.client.get(
            f"/api/matches?resume_id={resume_id}&q=JM1&include_semantic=false",
            headers=headers,
        )
        self.assertEqual(degraded_resp.status_code, 200)
        degraded = degraded_resp.json()
        self.assertTrue(degraded["degraded_mode"])
        self.assertIsNone(degraded["items"][0]["score_breakdown"]["semantic_score"])
        self.assertEqual(
            degraded["items"][0]["score_breakdown"]["active_components"],
            ["skill", "keyword"],
        )
