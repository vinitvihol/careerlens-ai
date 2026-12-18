from datetime import date
import json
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

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for p in (BACKEND_DIR, SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_jm3_stage3_test_split import verify_stage3_split_integrity  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.services.matching.catalog_cache import (  # noqa: E402
    JobCatalogSnapshot,
    get_catalog_cache_stats,
    reset_catalog_cache,
)
from app.services.matching.config import DEFAULT_EMBEDDING_MODEL  # noqa: E402
from app.services.matching.occupation_intelligence import (  # noqa: E402
    OccupationClassification,
    classify_job_occupation,
    compute_occupation_alignment,
)
from app.services.matching.semantic_matcher import SemanticMatcher, reset_semantic_matcher  # noqa: E402
from app.services.matching.seniority_intelligence import (  # noqa: E402
    classify_job_seniority,
    classify_resume_seniority,
    compute_seniority_alignment,
)
from app.services.matching.skill_intelligence import JobSkillProfile, compare_skills  # noqa: E402
from app.services.matching.taxonomy_v2 import (  # noqa: E402
    get_related_resume_skills,
    normalize_skill_list_v2,
)


def _pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


class SeniorityIntelligenceUnitTests(unittest.TestCase):
    """Evidence-first seniority tests covering date union, education exclusion, and abstention."""

    def test_education_dates_excluded_and_missing_work_dates_abstain(self) -> None:
        # Graduation year alone must NEVER synthesize work years
        edu_only = classify_resume_seniority(
            "Jane Doe\nEducation\nB.Sc. Computer Science, TU Munich (2016 - 2020)\nTechnical Skills\nPython, SQL",
            {
                "education": ["B.Sc. Computer Science (2016 - 2020)"],
                "work_experience": [],
                "professional_summary": "Backend engineer focused on Python and SQL.",
            },
            reference_date=date(2026, 12, 16),
        )
        self.assertEqual(edu_only.tier, "unknown")
        self.assertTrue(edu_only.is_uncertain)
        self.assertIsNone(edu_only.years_min)
        self.assertIsNone(edu_only.years_max)

        # Job lacking title level, structured experience_level, and years also abstains
        job_unknown = classify_job_seniority(
            "Software Engineer",
            None,
            "Build Python APIs and PostgreSQL schemas with our product engineering team.",
        )
        self.assertEqual(job_unknown.tier, "unknown")
        self.assertTrue(job_unknown.is_uncertain)
        self.assertIsNone(job_unknown.years_min)

        align_score, _note = compute_seniority_alignment(edu_only, job_unknown)
        self.assertIsNone(align_score)

    def test_overlapping_work_periods_merged_without_double_counting(self) -> None:
        # Role A: Jan 2023 - Dec 2025 (36 months) + overlapping Role B: Jun 2024 - Dec 2024 (7 months overlap)
        # Non-overlapping total must stay 36 months = 3.0 years ("mid"), NOT 43 months
        overlap_res = classify_resume_seniority(
            None,
            {
                "professional_summary": "Backend Engineer building distributed APIs.",
                "education": ["M.Sc. Computer Science (2018 - 2020)"],
                "work_experience": [
                    "Backend Engineer, Acme (Jan 2023 - Dec 2025)",
                    "Backend Consultant, SideProj (Jun 2024 - Dec 2024)",
                ],
            },
            reference_date=date(2026, 12, 16),
        )
        self.assertEqual(overlap_res.tier, "mid")
        self.assertEqual(overlap_res.years_min, 3.0)
        self.assertFalse(overlap_res.is_uncertain)

    def test_internship_isolation_and_asymmetric_seniority_penalties(self) -> None:
        intern_res = classify_resume_seniority(
            None,
            {
                "professional_summary": "Currently pursuing M.Sc. Computer Science.",
                "education": ["M.Sc. CS (2025 - 2027)"],
                "work_experience": ["Software Engineering Intern (May 2026 - Aug 2026)"],
            },
            reference_date=date(2026, 12, 16),
        )
        self.assertEqual(intern_res.tier, "intern")

        senior_res = classify_resume_seniority(
            None,
            {
                "professional_summary": "Senior Backend Engineer.",
                "work_experience": ["Senior Backend Engineer (Jan 2020 - Dec 2026)"],
            },
            reference_date=date(2026, 12, 16),
        )
        self.assertEqual(senior_res.tier, "senior")

        intern_job = classify_job_seniority("Data Analyst Intern (6 months)", None, "Support SQL reporting.")
        senior_job = classify_job_seniority("Staff Backend Engineer", "Senior", "6+ years of Python experience.")
        self.assertEqual(intern_job.tier, "intern")
        self.assertEqual(senior_job.tier, "lead_staff")

        # Senior -> Intern must trigger strong overqualification penalty (0.15)
        ov_score, _ = compute_seniority_alignment(senior_res, intern_job)
        self.assertEqual(ov_score, 0.15)

        # Intern -> Lead/Staff must trigger strong underqualification penalty (0.25)
        un_score, _ = compute_seniority_alignment(intern_res, senior_job)
        self.assertEqual(un_score, 0.25)

        # Exact fit -> 1.00
        exact_score, _ = compute_seniority_alignment(intern_res, intern_job)
        self.assertEqual(exact_score, 1.0)


class Stage3SkillOccupationAndResilienceTests(unittest.TestCase):
    """Tests for advisory related_skills, secondary occupation alignment, traps, and retry cooldown."""

    def test_related_skills_are_advisory_only_and_14_traps_pass(self) -> None:
        prof = JobSkillProfile(
            required_skills=["PostgreSQL", "FastAPI"],
            preferred_skills=[],
            required_skills_source="structured_field",
        )
        comp = compare_skills(["MySQL", "Django"], prof, normalize_fn=normalize_skill_list_v2)
        self.assertEqual(comp.matched_required, [])
        self.assertEqual(comp.required_coverage, 0.0)

        rel_notes = get_related_resume_skills(comp.missing_required, ["MySQL", "Django"])
        self.assertEqual(len(rel_notes), 2)
        self.assertEqual({r["missing_required"] for r in rel_notes}, {"PostgreSQL", "FastAPI"})

        bench = json.loads(
            (REPO_ROOT / "tests" / "backend" / "jm3_stage3_test_benchmark.json").read_text(encoding="utf-8")
        )
        for trap in bench["non_equivalence_traps"]:
            t_prof = JobSkillProfile(
                required_skills=[trap["job_required"]],
                preferred_skills=[],
                required_skills_source="structured_field",
            )
            t_comp = compare_skills(
                [trap["resume_skill"]], t_prof, normalize_fn=normalize_skill_list_v2
            )
            self.assertEqual(t_comp.matched_required, [])

    def test_hybrid_secondary_occupation_alignment(self) -> None:
        cloud_resume_occ = OccupationClassification(
            role_family="Cloud Computing",
            confidence="high",
            confidence_score=0.80,
            is_uncertain=False,
            esco_occupations=(),
            onet_soc_codes=(),
            evidence=("Cloud Engineer",),
        )
        job_occ = classify_job_occupation(
            "Cloud and Platform Engineer",
            "Provision Azure Kubernetes and Terraform IaC with CI/CD pipelines.",
            ["Azure", "Kubernetes", "Terraform", "Docker", "CI/CD"],
        )
        score, note = compute_occupation_alignment(cloud_resume_occ, job_occ)
        self.assertIsNotNone(score)
        assert score is not None
        self.assertGreaterEqual(score, 0.90)
        self.assertIn("Cloud Computing", note)

    def test_semantic_matcher_retry_cooldown_recovery(self) -> None:
        matcher = SemanticMatcher(
            model_name="nonexistent/transient-test-model",
            enabled=True,
            retry_cooldown_seconds=10,
        )
        first = matcher.score_jobs("Python FastAPI", [("1", "Python API")], include_semantic=True)
        self.assertFalse(first.available)
        self.assertEqual(first.state, "unavailable")

        # Advance cooldown and verify recovery succeeds without restart
        import numpy as np
        from types import SimpleNamespace

        class _FakeModel:
            def encode(self, texts, **_kw):
                return np.ones((len(texts), 4), dtype=float) * 0.5

        fake_mod = SimpleNamespace(SentenceTransformer=lambda *_a, **_kw: _FakeModel())
        matcher._last_failure_monotonic = 0.0
        with (
            patch("app.services.matching.semantic_matcher.time.monotonic", return_value=50.0),
            patch.dict(sys.modules, {"sentence_transformers": fake_mod}),
        ):
            second = matcher.score_jobs("Python FastAPI", [("1", "Python API")], include_semantic=True)
            self.assertTrue(second.available)
            self.assertEqual(second.state, "ready")

    def test_stage3_independent_benchmark_anti_leakage(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured.")
        audit = verify_stage3_split_integrity()
        self.assertTrue(audit["passed"])
        self.assertEqual(audit["company_overlaps_with_db"], 0)
        self.assertEqual(audit["company_overlaps_with_stage2_holdout"], 0)
        self.assertEqual(audit["url_overlaps_with_db"], 0)
        self.assertLess(audit["max_db_5shingle_jaccard"], 0.45)
        self.assertEqual(audit["jobs_count"], 36)
        self.assertEqual(audit["queries_count"], 30)


class Stage3CatalogCacheAndParityApiTests(unittest.TestCase):
    """End-to-end API tests for cache privacy, invalidation, list/detail parity, and explanation_details."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.test_secret = secrets.token_urlsafe(32)

    def test_catalog_cache_invalidation_parity_and_explanation_details(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured.")

        reset_catalog_cache()
        reset_semantic_matcher()
        with tempfile.TemporaryDirectory() as tmp:
            conn = engine.connect()
            tx = conn.begin()
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            settings = Settings(
                JWT_SECRET_KEY=self.test_secret,
                JWT_ALGORITHM="HS256",
                JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30,
                RESUME_UPLOAD_DIR=tmp,
                MAX_RESUME_FILE_SIZE_BYTES=512 * 1024,
                MATCHING_SEMANTIC_ENABLED=False,
                MATCHING_EMBEDDING_MODEL=DEFAULT_EMBEDDING_MODEL,
                MATCHING_ENGINE_VERSION="jm1",
            )
            app.dependency_overrides[get_db] = lambda: db
            app.dependency_overrides[get_settings] = lambda: settings
            client = TestClient(app)

            try:
                # 1. Verify catalog snapshot exposes zero private resume fields
                self.assertTrue(
                    {"job_ids", "profiles", "occupations", "seniorities", "bm25_index"}.issubset(
                        JobCatalogSnapshot.__dataclass_fields__.keys()
                    )
                )
                for forbidden in ("resume", "user", "candidate"):
                    for fname in JobCatalogSnapshot.__dataclass_fields__:
                        self.assertNotIn(forbidden, fname)

                reg = client.post(
                    "/api/auth/register",
                    json={"email": "stage3.api@example.com", "password": "Stage3Pass!2026", "full_name": "Stage3 User"},
                )
                self.assertEqual(reg.status_code, 201)
                headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
                up = client.post(
                    "/api/resumes/upload",
                    headers=headers,
                    files={
                        "file": (
                            "resume.pdf",
                            _pdf_bytes(
                                "Senior Backend Python Engineer\n"
                                "Experience\nSenior Python Engineer (Jan 2020 - Dec 2026)\n"
                                "Technical Skills\nPython, MySQL, Django, Docker"
                            ),
                            "application/pdf",
                        )
                    },
                )
                self.assertEqual(up.status_code, 201)
                rid = up.json()["id"]

                # 2. Insert job, hit list + detail, confirm parity == 0.0 and explanation_details populated on jm3
                job = Job(
                    title="Senior Python Backend Engineer Stage3Test",
                    company="Stage3 Parity Labs",
                    location="Remote",
                    description="<h3>Requirements</h3><ul><li>Python, FastAPI, PostgreSQL</li></ul>",
                    required_skills=[],
                    employment_type="full_time",
                    experience_level="Senior",
                    source_name="test_fixture",
                    source_url="https://example.com/jobs/s3-parity",
                    dedup_key=f"s3-parity-{uuid.uuid4()}",
                )
                db.add(job)
                db.flush()

                r_list = client.get(
                    f"/api/matches?resume_id={rid}&q=Stage3Test&include_semantic=false&engine_version=jm3",
                    headers=headers,
                )
                self.assertEqual(r_list.status_code, 200)
                list_item = r_list.json()["items"][0]

                r_det = client.get(
                    f"/api/matches/{job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3",
                    headers=headers,
                )
                self.assertEqual(r_det.status_code, 200)
                det_data = r_det.json()
                det_item = det_data["match"]

                self.assertEqual(list_item["overall_score"], det_item["overall_score"])
                self.assertEqual(list_item["score_breakdown"], det_item["score_breakdown"])
                self.assertIsNotNone(det_item["explanation_details"])
                self.assertIsNotNone(det_item["job_seniority"])
                self.assertIsNotNone(det_data["resume_seniority"])
                self.assertEqual(det_data["resume_seniority"]["tier"], "senior")
                # MySQL / Django on resume -> advisory notes for missing PostgreSQL / FastAPI
                rel_missing = {r["missing_required"] for r in det_item["explanation_details"]["related_resume_skills"]}
                self.assertEqual(rel_missing, {"PostgreSQL", "FastAPI"})

                # JM-1 stays unchanged and exposes None for Stage 3 detail objects
                r_jm1 = client.get(
                    f"/api/matches/{job.id}?resume_id={rid}&include_semantic=false",
                    headers=headers,
                )
                self.assertEqual(r_jm1.status_code, 200)
                self.assertIsNone(r_jm1.json()["resume_seniority"])
                self.assertIsNone(r_jm1.json()["match"]["explanation_details"])

                # 3. Warm cache hit confirmed, then UPDATE invalidates cache immediately
                misses_before = get_catalog_cache_stats()["misses"]
                job.required_skills = ["Python", "FastAPI", "PostgreSQL", "Kubernetes"]
                db.flush()
                r_after_upd = client.get(
                    f"/api/matches/{job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3",
                    headers=headers,
                )
                self.assertEqual(r_after_upd.status_code, 200)
                self.assertIn("Kubernetes", r_after_upd.json()["job_required_skills"])
                self.assertGreater(get_catalog_cache_stats()["misses"], misses_before)

                # 4. DELETE invalidates cache immediately
                misses_before_del = get_catalog_cache_stats()["misses"]
                db.delete(job)
                db.flush()
                self.assertEqual(
                    client.get(
                        f"/api/matches/{job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3",
                        headers=headers,
                    ).status_code,
                    404,
                )
                r_list_after_filtered = client.get(
                    f"/api/matches?resume_id={rid}&q=Stage3Test&include_semantic=false&engine_version=jm3",
                    headers=headers,
                )
                self.assertEqual(r_list_after_filtered.json()["total"], 0)
                # Full catalog query triggers catalog rebuild and confirms deleted ID is gone
                r_list_after = client.get(
                    f"/api/matches?resume_id={rid}&limit=5&include_semantic=false&engine_version=jm3",
                    headers=headers,
                )
                self.assertEqual(r_list_after.status_code, 200)
                self.assertGreater(get_catalog_cache_stats()["misses"], misses_before_del)
            finally:
                app.dependency_overrides.clear()
                reset_catalog_cache()
                reset_semantic_matcher()
                db.close()
                if tx.is_active:
                    tx.rollback()
                conn.close()


if __name__ == "__main__":
    unittest.main()
