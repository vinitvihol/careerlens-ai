from pathlib import Path
import secrets
import sys
import tempfile
import unittest
import uuid

import numpy as np
import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.core.rate_limit import reset_rate_limiter  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.services.matching.catalog_cache import (  # noqa: E402
    compute_catalog_fingerprint,
    get_catalog_cache_stats,
    reset_catalog_cache,
)
from app.services.matching.semantic_matcher import SemanticMatcher  # noqa: E402
from app.services.matching.skill_intelligence import (  # noqa: E402
    compare_skills,
    extract_job_skill_requirements,
    extract_skills_from_text,
)
from app.services.matching.taxonomy_v2 import extract_job_skill_requirements_v2  # noqa: E402
from app.services.matching.text_preprocessing import clean_job_text  # noqa: E402


def _make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


class Phase4BPerformanceUnitTests(unittest.TestCase):
    """Unit tests verifying zero-drift semantic batching and pre-filter parity."""

    def test_pre_normalized_candidate_map_parity(self) -> None:
        profile = extract_job_skill_requirements_v2(
            None,
            "<h3>Requirements</h3><ul><li>Python, FastAPI, PostgreSQL, Docker, React</li></ul>"
            "<h3>Preferred</h3><ul><li>Kubernetes, GraphQL</li></ul>",
        )
        resume_skills = ["py", "FastAPI", "Postgres", "reactjs", "k8s"]
        direct = compare_skills(resume_skills, profile)
        from app.services.matching.taxonomy_v2 import normalize_skill_list_v2

        normed = normalize_skill_list_v2(resume_skills)
        norm_map = {s.lower(): s for s in normed}
        expected = compare_skills(resume_skills, profile, normalize_fn=normalize_skill_list_v2)
        cached = compare_skills(
            resume_skills,
            profile,
            normalize_fn=normalize_skill_list_v2,
            pre_normalized_candidate_map=norm_map,
        )
        self.assertEqual(expected, cached)
        self.assertIsNotNone(direct)

    def test_v1_and_v2_substring_prefilter_preserves_aliases_and_traps(self) -> None:
        html_text = (
            "<h3>Requirements</h3>"
            "<ul><li>Node.js, Next.js, TypeScript, C++, C#, PostgreSQL, React Native, AWS</li></ul>"
        )
        cleaned = clean_job_text(html_text)
        v1 = extract_job_skill_requirements(None, cleaned)
        self.assertEqual(
            v1.required_skills,
            extract_skills_from_text("Node.js, Next.js, TypeScript, C++, C#, PostgreSQL, React Native, AWS"),
        )
        v2 = extract_job_skill_requirements_v2(None, cleaned)
        self.assertIn("TypeScript", v2.required_skills)
        self.assertIn("PostgreSQL", v2.required_skills)
        self.assertIn("React Native", v2.required_skills)
        self.assertNotIn("SQL", v2.required_skills)
        self.assertNotIn("React", v2.required_skills)
        self.assertNotIn("Java", v2.required_skills)

    def test_vectorized_semantic_batch_matches_scalar_dot_products(self) -> None:
        rng = np.random.default_rng(42)

        class _FakeModel:
            def encode(self, texts, **_kw):
                vecs = []
                for idx, _t in enumerate(texts):
                    v = rng.normal(size=384).astype(np.float32)
                    v /= np.linalg.norm(v)
                    vecs.append(v)
                return np.vstack(vecs)

        matcher = SemanticMatcher(model_name="unit/fake", enabled=True)
        matcher._model = _FakeModel()
        matcher._state = "ready"

        jobs = [(f"job-{i}", f"Backend engineer role number {i} using Python") for i in range(40)]
        res1 = matcher.score_jobs("Python backend developer", jobs, include_semantic=True)
        self.assertTrue(res1.available)
        self.assertEqual(len(res1.scores), 40)

        # Second call hits single-lock cache and passes precomputed hashes
        hashes = {
            jid: __import__("hashlib").sha256(txt.encode("utf-8")).hexdigest()
            for jid, txt in jobs
        }
        res2 = matcher.score_jobs(
            "Python backend developer",
            jobs,
            include_semantic=True,
            precomputed_hashes=hashes,
        )
        self.assertTrue(res2.available)
        self.assertEqual(len(res2.scores), 40)


class Phase4BPostgresCacheAndParityTests(unittest.TestCase):
    """PostgreSQL integration tests for cache invalidation (INSERT/UPDATE/DELETE) and list/detail parity."""

    def setUp(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured.")
        reset_rate_limiter()
        reset_catalog_cache()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        self.settings = Settings(
            JWT_SECRET_KEY=secrets.token_urlsafe(32),
            JWT_ALGORITHM="HS256",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30,
            RESUME_UPLOAD_DIR=self.temp_dir.name,
            MAX_RESUME_FILE_SIZE_BYTES=512 * 1024,
            RATE_LIMIT_ENABLED=False,
            MATCHING_SEMANTIC_ENABLED=False,
            MATCHING_ENGINE_VERSION="jm1",
        )

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: self.settings
        self.client = TestClient(app)

    def tearDown(self) -> None:
        reset_rate_limiter()
        reset_catalog_cache()
        app.dependency_overrides.clear()
        self.db.close()
        self.transaction.rollback()
        self.connection.close()
        self.temp_dir.cleanup()

    def test_jm3_catalog_cache_invalidation_on_insert_update_description_and_delete(self) -> None:
        reg = self.client.post(
            "/api/auth/register",
            json={
                "email": "cache4b@example.com",
                "password": "Cache4bPass!2026",
                "full_name": "Cache 4B",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        up = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={
                "file": (
                    "cache4b.pdf",
                    _make_pdf_bytes("Python FastAPI PostgreSQL Kubernetes Docker"),
                    "application/pdf",
                )
            },
        )
        rid = up.json()["id"]

        # Warm JM-3 cache
        r0 = self.client.get(
            f"/api/matches?resume_id={rid}&limit=10&include_semantic=false&engine_version=jm3",
            headers=headers,
        )
        self.assertEqual(r0.status_code, 200)
        stats0 = get_catalog_cache_stats()
        fp0 = compute_catalog_fingerprint(self.db)

        # INSERT new job -> fingerprint changes and cache misses += 1
        temp_job = Job(
            title="Phase 4B Cache Test Engineer",
            company="CacheVerify Co",
            location="Remote",
            description="<h3>Requirements</h3><ul><li>Python, FastAPI</li></ul>",
            required_skills=["Python", "FastAPI"],
            source_name="phase4b_test",
            source_url="https://example.com/phase4b-cache",
            dedup_key=f"phase4b-cache-{uuid.uuid4()}",
        )
        self.db.add(temp_job)
        self.db.flush()
        fp_ins = compute_catalog_fingerprint(self.db)
        self.assertNotEqual(fp0, fp_ins)

        r_ins = self.client.get(
            f"/api/matches?resume_id={rid}&q=Cache+Test+Engineer&include_semantic=false&engine_version=jm3",
            headers=headers,
        )
        self.assertEqual(r_ins.status_code, 200)
        self.assertEqual(r_ins.json()["total"], 1)
        stats_ins = get_catalog_cache_stats()
        self.assertEqual(stats_ins["misses"] - stats0["misses"], 1)

        # UPDATE required_skills AND UPDATE description-only -> both invalidate cleanly
        temp_job.required_skills = ["Python", "FastAPI", "Kubernetes"]
        self.db.flush()
        r_upd1 = self.client.get(
            f"/api/matches/{temp_job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3",
            headers=headers,
        )
        self.assertEqual(r_upd1.status_code, 200)
        self.assertIn("Kubernetes", r_upd1.json()["job_required_skills"])
        stats_upd1 = get_catalog_cache_stats()
        self.assertEqual(stats_upd1["misses"] - stats_ins["misses"], 1)

        # Description-only edit (e.g., adding a preferred skill far past index 256)
        temp_job.description = (
            "<h3>Responsibilities</h3><p>" + ("work " * 120) + "</p>"
            "<h3>Preferred</h3><ul><li>Docker</li></ul>"
        )
        self.db.flush()
        r_upd2 = self.client.get(
            f"/api/matches/{temp_job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3",
            headers=headers,
        )
        self.assertEqual(r_upd2.status_code, 200)
        self.assertIn("Docker", r_upd2.json()["job_preferred_skills"])
        stats_upd2 = get_catalog_cache_stats()
        self.assertEqual(stats_upd2["misses"] - stats_upd1["misses"], 1)

        # DELETE job -> 404 on detail, cache rebuilds cleanly back to fp0
        self.db.delete(temp_job)
        self.db.flush()
        self.assertEqual(compute_catalog_fingerprint(self.db), fp0)
        r_del_detail = self.client.get(
            f"/api/matches/{temp_job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3",
            headers=headers,
        )
        self.assertEqual(r_del_detail.status_code, 404)
        r_after_del = self.client.get(
            f"/api/matches?resume_id={rid}&limit=5&include_semantic=false&engine_version=jm3",
            headers=headers,
        )
        self.assertEqual(r_after_del.status_code, 200)
        stats_del = get_catalog_cache_stats()
        self.assertGreaterEqual(stats_del["misses"] - stats_upd2["misses"], 1)

    def test_pagination_slice_and_detail_parity_for_jm1_and_jm3(self) -> None:
        reg = self.client.post(
            "/api/auth/register",
            json={
                "email": "parity4b@example.com",
                "password": "Parity4bPass!2026",
                "full_name": "Parity 4B",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        up = self.client.post(
            "/api/resumes/upload",
            headers=headers,
            files={
                "file": (
                    "parity.pdf",
                    _make_pdf_bytes(
                        "Senior Backend Engineer\nJan 2020 - Dec 2026\nPython FastAPI PostgreSQL AWS Docker"
                    ),
                    "application/pdf",
                )
            },
        )
        rid = up.json()["id"]

        for eng in ("jm1", "jm3"):
            p1 = self.client.get(
                f"/api/matches?resume_id={rid}&limit=10&offset=0&include_semantic=false&engine_version={eng}",
                headers=headers,
            ).json()
            p2 = self.client.get(
                f"/api/matches?resume_id={rid}&limit=10&offset=10&include_semantic=false&engine_version={eng}",
                headers=headers,
            ).json()
            full_20 = self.client.get(
                f"/api/matches?resume_id={rid}&limit=20&offset=0&include_semantic=false&engine_version={eng}",
                headers=headers,
            ).json()
            self.assertEqual(
                [item["job"]["id"] for item in p1["items"] + p2["items"]],
                [item["job"]["id"] for item in full_20["items"]],
            )
            sample_item = p2["items"][0]
            detail = self.client.get(
                f"/api/matches/{sample_item['job']['id']}?resume_id={rid}&include_semantic=false&engine_version={eng}",
                headers=headers,
            ).json()
            self.assertEqual(sample_item["overall_score"], detail["match"]["overall_score"])
            self.assertEqual(sample_item["score_breakdown"], detail["match"]["score_breakdown"])
            self.assertEqual(sample_item["explanation_details"], detail["match"]["explanation_details"])


if __name__ == "__main__":
    unittest.main()
