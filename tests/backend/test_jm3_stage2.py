import json
from pathlib import Path
import secrets
import sys
import tempfile
import unittest
import uuid

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.services.matching.config import (  # noqa: E402
    DEFAULT_EMBEDDING_MODEL,
    JM3_SCORING_VERSION,
    JM3_SKILL_TAXONOMY_VERSION,
    SCORING_VERSION,
    SKILL_TAXONOMY_VERSION,
)
from app.services.matching.occupation_intelligence import (  # noqa: E402
    classify_job_occupation,
    classify_resume_occupation,
    compute_occupation_alignment,
)
from app.services.matching.semantic_matcher import reset_semantic_matcher  # noqa: E402
from app.services.matching.skill_intelligence import compare_skills  # noqa: E402
from app.services.matching.taxonomy_v2 import (  # noqa: E402
    extract_job_skill_requirements_v2,
    extract_resume_skills_v2,
    get_skill_definition,
    get_taxonomy_metadata,
    load_taxonomy_v2_data,
    normalize_skill_list_v2,
    normalize_skill_name_v2,
)
from app.services.matching.text_preprocessing import clean_job_text  # noqa: E402


def _build_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


class EscoOnetTaxonomyV2Tests(unittest.TestCase):
    """Tests for ESCO v1.2.1 & O*NET(R) taxonomy integrity, non-equivalence, and extraction provenance."""

    def test_taxonomy_metadata_categories_and_attribution(self) -> None:
        meta = get_taxonomy_metadata()
        self.assertEqual(meta["version"], JM3_SKILL_TAXONOMY_VERSION)
        self.assertGreaterEqual(meta["skill_count"], 100)
        self.assertEqual(
            set(meta["categories"]),
            {
                "programming_language",
                "framework_library",
                "tool_technology",
                "platform_database",
                "occupational_competency",
            },
        )
        sources = meta["sources"]
        self.assertIn("CC BY 4.0", sources["esco"]["license"])
        self.assertEqual(sources["esco"]["version"], "v1.2.1")
        self.assertTrue(sources["esco"]["commercial_use_permitted"])
        self.assertIn("CC BY 4.0", sources["onet"]["license"])
        self.assertIn("O*NET", sources["onet"]["trademark_notice"])

        # Verified ESCO URIs follow data.europa.eu scheme; tools absent remain None
        py_def = get_skill_definition("Python")
        assert py_def is not None
        self.assertTrue(
            (py_def.esco_uri or "").startswith("http://data.europa.eu/esco/skill/")
        )
        self.assertEqual(py_def.category, "programming_language")

        fastapi_def = get_skill_definition("FastAPI")
        assert fastapi_def is not None
        self.assertIsNone(fastapi_def.esco_uri)
        self.assertEqual(fastapi_def.category, "framework_library")

    def test_strict_non_equivalence_pairs(self) -> None:
        raw_data = load_taxonomy_v2_data()
        for a, b in raw_data["non_equivalent_pairs"]:
            self.assertNotEqual(
                normalize_skill_name_v2(a).lower(),
                normalize_skill_name_v2(b).lower(),
                f"{a} must not normalize to the same canonical term as {b}",
            )

        # Span reservation & suffix safety: JavaScript != Java, React Native != React, PostgreSQL != SQL
        prof = extract_job_skill_requirements_v2(
            [],
            clean_job_text(
                "<h3>Requirements</h3><ul>"
                "<li>JavaScript, React Native, PostgreSQL, C++, C#.</li>"
                "</ul>"
            ),
        )
        req_set = set(prof.required_skills)
        self.assertEqual(
            req_set, {"JavaScript", "React Native", "PostgreSQL", "C++", "C#"}
        )
        self.assertNotIn("Java", req_set)
        self.assertNotIn("React", req_set)
        self.assertNotIn("SQL", req_set)
        self.assertNotIn("C", req_set)

    def test_boilerplate_rejection_inline_preference_and_contextual_tokens(self) -> None:
        raw_html = (
            "<h3>About Us</h3><p>We run internal Kubernetes, Redis, and Snowflake clusters.</p>"
            "<h3>Responsibilities</h3><p>Hands-on work with Azure and Docker deployments.</p>"
            "<h3>What You Bring</h3><ul>"
            "<li>5+ years in Python, FastAPI, Oracle DB.</li>"
            "<li>Multi-cloud AWS experience (with GCP a plus).</li>"
            "<li>REST APIs experience is an asset.</li>"
            "<li>Experience in Python, R, or Go and embedded C/C++.</li>"
            "</ul>"
            "<h3>Desirable</h3><ul><li>Terraform and GraphQL.</li></ul>"
        )
        profile = extract_job_skill_requirements_v2([], clean_job_text(raw_html))

        # Required skills come strictly from What You Bring (excluding inline plus/asset)
        for expected_req in ("Python", "FastAPI", "Oracle Database", "AWS", "R", "Go", "C", "C++"):
            self.assertIn(expected_req, profile.required_skills)

        # Inline plus/asset & Desirable route to preferred_skills
        for expected_pref in ("GCP", "REST API", "Terraform", "GraphQL"):
            self.assertIn(expected_pref, profile.preferred_skills)

        # Boilerplate (Kubernetes, Redis, Snowflake) & Responsibilities (Azure, Docker) stay body mentions only
        for non_req in ("Kubernetes", "Redis", "Snowflake", "Azure", "Docker"):
            self.assertNotIn(non_req, profile.required_skills)
            self.assertIn(non_req, profile.mentioned_skills)

        # Every evidence item retains provenance snippet and level
        by_name = {ev.canonical_name: ev for ev in profile.evidence}
        self.assertEqual(by_name["Python"].requirement_level, "required")
        self.assertEqual(by_name["GCP"].evidence_source, "contextual_preference_cue")
        self.assertEqual(by_name["Terraform"].evidence_source, "preferred_section")
        self.assertEqual(by_name["Kubernetes"].evidence_source, "body_mention")

        # Ambiguous prose words must NOT trigger short language tokens C, R, Go
        noisy_text = "We go to market fast in R&D and deliver Class C enterprise compliance."
        res = extract_resume_skills_v2(noisy_text, None)
        self.assertNotIn("Go", res)
        self.assertNotIn("R", res)
        self.assertNotIn("C", res)


class OccupationIntelligenceTests(unittest.TestCase):
    """Tests for ESCO/O*NET grounded occupation classification, disambiguation, and abstention."""

    def test_six_role_families_and_ambiguous_title_resolution(self) -> None:
        # 1. Ambiguous title resolved from description context & ESCO/O*NET skill priors
        ambig = classify_job_occupation(
            "Senior Principal Technical Consultant",
            "Architect microservices, REST APIs, Python/FastAPI backend services, and unit testing.",
            ["Python", "FastAPI", "PostgreSQL", "REST API", "Microservices"],
        )
        self.assertEqual(ambig.role_family, "Software Engineering")
        self.assertFalse(ambig.is_uncertain)
        self.assertTrue(len(ambig.esco_occupations) >= 1)
        self.assertTrue(len(ambig.onet_soc_codes) >= 1)

        # 2. Ambiguous 'Systems Engineer' with DevOps/Kubernetes stack -> DevOps
        sys_devops = classify_job_occupation(
            "Senior Systems Engineer",
            "Manage Kubernetes clusters, Terraform IaC, CI/CD pipelines, and observability on Linux.",
            ["Kubernetes", "Terraform", "Docker", "CI/CD", "Linux", "Prometheus"],
        )
        self.assertEqual(sys_devops.role_family, "DevOps")

        # 3. Direct Data Analytics classification
        da = classify_job_occupation(
            "Senior BI Analyst",
            "Own KPI reporting dashboards in Power BI, Tableau, Snowflake, and SQL queries.",
            ["SQL", "Power BI", "Tableau", "Snowflake", "Data Analysis"],
        )
        self.assertEqual(da.role_family, "Data Analytics")

    def test_explicit_uncertain_abstention_and_null_alignment(self) -> None:
        # Out-of-domain mechanical engineer must abstain rather than misclassify into tech
        mech = classify_job_occupation(
            "Senior Mechanical Design Engineer - Structures & Systems",
            "Design aerospace metallic and composite airframe structures using CAD.",
            [],
        )
        self.assertTrue(mech.is_uncertain)
        self.assertEqual(mech.role_family, "Unknown / Uncertain")
        self.assertIsNotNone(mech.uncertainty_reason)

        # Sparse ambiguous title with zero skills also abstains
        vague = classify_job_occupation("Associate Consultant", "Support cross-functional clients.", [])
        self.assertTrue(vague.is_uncertain)
        self.assertEqual(vague.role_family, "Unknown / Uncertain")

        resume_occ = classify_resume_occupation(
            "Backend Python Engineer building REST APIs and microservices with PostgreSQL.",
            {"technical_skills": ["Python", "FastAPI", "PostgreSQL"]},
            ["Python", "FastAPI", "PostgreSQL"],
        )
        score, _note = compute_occupation_alignment(resume_occ, mech)
        self.assertEqual(score, 0.10)
        self.assertTrue(mech.is_out_of_scope)
        vague_score, _vague_note = compute_occupation_alignment(resume_occ, vague)
        self.assertIsNone(vague_score)
        self.assertFalse(vague.is_out_of_scope)


class Stage2SplitsAndApiCompatibilityTests(unittest.TestCase):
    """Tests for split anti-leakage guarantees and JM-1 vs JM-3 API rollback compatibility."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.test_secret = secrets.token_urlsafe(32)

    def test_frozen_splits_have_zero_company_or_near_dup_leakage(self) -> None:
        splits_path = REPO_ROOT / "tests" / "backend" / "jm3_stage2_splits.json"
        self.assertTrue(splits_path.exists())
        payload = json.loads(splits_path.read_text(encoding="utf-8"))
        audit = payload["metadata"]["anti_leakage_audit"]
        self.assertTrue(audit["passed"])
        self.assertEqual(audit["company_overlaps"], {"dev_val": 0, "dev_test": 0, "val_test": 0})
        self.assertEqual(audit["cross_split_near_duplicates"], 0)
        self.assertEqual(
            payload["splits"]["dev"]["count"]
            + payload["splits"]["val"]["count"]
            + payload["splits"]["test"]["count"],
            payload["metadata"]["total_jobs"],
        )

    def test_api_default_jm1_preserved_and_jm3_toggle_plus_rollback(self) -> None:
        if engine is None:
            self.skipTest("DATABASE_URL is not configured in .env")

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
                # 1. Default health reports JM-1 unchanged; ?engine_version=jm3 reports Stage 2
                h_jm1 = client.get("/api/matching/health").json()
                self.assertEqual(h_jm1["engine_version"], "jm1")
                self.assertEqual(h_jm1["scoring_version"], SCORING_VERSION)
                self.assertEqual(h_jm1["skill_taxonomy_version"], SKILL_TAXONOMY_VERSION)
                self.assertIn("jm3", h_jm1["available_engine_versions"])

                h_jm3 = client.get("/api/matching/health?engine_version=jm3").json()
                self.assertEqual(h_jm3["engine_version"], "jm3")
                self.assertEqual(h_jm3["scoring_version"], JM3_SCORING_VERSION)
                self.assertEqual(h_jm3["skill_taxonomy_version"], JM3_SKILL_TAXONOMY_VERSION)
                self.assertAlmostEqual(h_jm3["default_weights"]["occupation"], 0.12, places=3)
                self.assertAlmostEqual(h_jm3["default_weights"]["seniority"], 0.08, places=3)

                # 2. Seed controlled job whose heading uses Stage 2 patterns ("What We're Looking For")
                job = Job(
                    title="JM3 Stage2 Python AI Engineer",
                    company="Stage2 Test Labs",
                    location="Bengaluru, India",
                    description=(
                        "<h3>About Us</h3><p>Internal Kubernetes ops team.</p>"
                        "<h3>What We're Looking For</h3><ul>"
                        "<li>Python, FastAPI, Large Language Models, RAG.</li>"
                        "<li>TensorFlow is a plus.</li></ul>"
                    ),
                    required_skills=[],
                    employment_type="full_time",
                    experience_level="Mid",
                    source_name="test_fixture",
                    source_url="https://example.com/jobs/jm3-stage2-ai",
                    dedup_key=f"test-jm3-stage2-{uuid.uuid4()}",
                )
                db.add(job)
                db.flush()

                reg = client.post(
                    "/api/auth/register",
                    json={
                        "email": "jm3.stage2@example.com",
                        "password": "MatchPass!2026",
                        "full_name": "Stage2 Test User",
                    },
                )
                self.assertEqual(reg.status_code, 201)
                headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
                up = client.post(
                    "/api/resumes/upload",
                    headers=headers,
                    files={
                        "file": (
                            "resume.pdf",
                            _build_pdf_bytes(
                                "AI ML Engineer\nTechnical Skills\nPython, FastAPI, LLMs, RAG, TensorFlow"
                            ),
                            "application/pdf",
                        )
                    },
                )
                self.assertEqual(up.status_code, 201)
                rid = up.json()["id"]

                # Default (JM-1): preserves v1 scoring_version & zero occupation field
                res_jm1 = client.get(
                    f"/api/matches/{job.id}?resume_id={rid}&include_semantic=false",
                    headers=headers,
                )
                self.assertEqual(res_jm1.status_code, 200)
                d1 = res_jm1.json()
                self.assertEqual(d1["scoring_version"], SCORING_VERSION)
                self.assertIsNone(d1["resume_occupation"])
                self.assertEqual(d1["job_skill_evidence"], [])

                # JM-3 Stage 2: extracts requirements, prefers TensorFlow, includes ESCO/O*NET occupation
                res_jm3 = client.get(
                    f"/api/matches/{job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3",
                    headers=headers,
                )
                self.assertEqual(res_jm3.status_code, 200)
                d3 = res_jm3.json()
                self.assertEqual(d3["scoring_version"], JM3_SCORING_VERSION)
                self.assertEqual(d3["skill_taxonomy_version"], JM3_SKILL_TAXONOMY_VERSION)
                self.assertIn("Python", d3["job_required_skills"])
                self.assertIn("Large Language Models", d3["job_required_skills"])
                self.assertIn("TensorFlow", d3["job_preferred_skills"])
                self.assertIn("Kubernetes", d3["job_mentioned_skills"])
                self.assertNotIn("Kubernetes", d3["job_required_skills"])
                self.assertEqual(
                    d3["match"]["job_occupation"]["role_family"],
                    "AI & Machine Learning",
                )
                self.assertGreater(len(d3["job_skill_evidence"]), 0)

                # Explicit JM-1 rollback query still works identically
                res_back = client.get(
                    f"/api/matches?resume_id={rid}&q=Stage2&include_semantic=false&engine_version=jm1",
                    headers=headers,
                )
                self.assertEqual(res_back.status_code, 200)
                self.assertEqual(res_back.json()["scoring_version"], SCORING_VERSION)
            finally:
                app.dependency_overrides.clear()
                reset_semantic_matcher()
                db.close()
                if tx.is_active:
                    tx.rollback()
                conn.close()


class Stage2V21AuditHardeningTests(unittest.TestCase):
    """Tests for JM-3 v2.1-esco-onet heading, intro-cue, Salesforce/Apex, occupation, and holdout integrity fixes."""

    def test_v21_salesforce_contextual_apex_lwc_and_drupal(self) -> None:
        self.assertEqual(JM3_SKILL_TAXONOMY_VERSION, "v2.2-esco-onet")
        self.assertEqual(normalize_skill_name_v2("sfdc"), "Salesforce")
        self.assertEqual(normalize_skill_name_v2("Lightning Web Components"), "LWC")
        self.assertEqual(normalize_skill_name_v2("drupal"), "Drupal")

        sf_html = (
            "<h3>Skills, Knowledge & Experience</h3><ul>"
            "<li>3+ years Salesforce development using Apex, SOQL, and LWC.</li>"
            "<li>Bonus: Drupal CMS integration experience.</li></ul>"
        )
        sf_prof = extract_job_skill_requirements_v2([], clean_job_text(sf_html))
        self.assertIn("Salesforce", sf_prof.required_skills)
        self.assertIn("Apex", sf_prof.required_skills)
        self.assertIn("LWC", sf_prof.required_skills)
        self.assertIn("Drupal", sf_prof.preferred_skills)

        # Generic English prose containing "apex" without Salesforce context must NOT extract Apex
        generic_prof = extract_job_skill_requirements_v2(
            [],
            clean_job_text(
                "<h3>Requirements</h3><p>Work at the apex of distributed Python architecture.</p>"
            ),
        )
        self.assertIn("Python", generic_prof.required_skills)
        self.assertNotIn("Apex", generic_prof.required_skills)
        self.assertNotIn("Apex", extract_resume_skills_v2("Joined an apex engineering team using Python.", None))

    def test_v21_compound_emoji_headings_and_intro_vs_responsibilities(self) -> None:
        raw_html = (
            "<h3>Description</h3>"
            "<p>At Acme we have deep expertise in Kubernetes and Snowflake.</p>"
            "<p>Candidates need hands-on experience with PostgreSQL and Redis.</p>"
            "<h3>What You'll Do</h3>"
            "<p>Proven experience in Terraform infrastructure will help teammates.</p>"
            "<h3>🔧 Must-Have Skills (non-negotiable)</h3>"
            "<ul><li>Python and FastAPI.</li></ul>"
            "<h3>What are we looking for❓</h3>"
            "<ul><li>Docker.</li></ul>"
            "<h3>Qualification / Skill Set Requirement</h3>"
            "<ul><li>GraphQL.</li></ul>"
        )
        prof = extract_job_skill_requirements_v2([], clean_job_text(raw_html))
        for expected in ("PostgreSQL", "Redis", "Python", "FastAPI", "Docker", "GraphQL"):
            self.assertIn(expected, prof.required_skills)
        for non_req in ("Kubernetes", "Snowflake", "Terraform"):
            self.assertNotIn(non_req, prof.required_skills)
            self.assertIn(non_req, prof.mentioned_skills)

    def test_v21_occupation_ai_platform_salesforce_and_secondary_family(self) -> None:
        ai_plat = classify_job_occupation(
            "AI Platform Engineer",
            "Operationalize OpenAI/Anthropic LLM serving and GraphRAG on Kubernetes with Terraform.",
            ["Kubernetes", "Terraform", "ArgoCD", "GitHub Actions", "Retrieval-Augmented Generation"],
        )
        self.assertEqual(ai_plat.role_family, "AI & Machine Learning")

        plat_devops = classify_job_occupation(
            "Principal Platform Engineer",
            "Own multi-tenant SaaS SLOs, CI/CD golden paths, Kubernetes clusters, and Datadog.",
            ["Kubernetes", "Terraform", "Azure", "Datadog", "CI/CD"],
        )
        self.assertEqual(plat_devops.role_family, "DevOps")

        sf_dev = classify_job_occupation(
            "Salesforce Developer (f/m/x)",
            "Develop enterprise CRM integrations and REST APIs using Salesforce Apex and LWC.",
            ["Salesforce", "Apex", "LWC", "REST API"],
        )
        self.assertEqual(sf_dev.role_family, "Software Engineering")

        hybrid_cloud = classify_job_occupation(
            "Senior Cloud Engineer (Kubernetes)",
            "Manage AWS EKS Kubernetes clusters, Terraform IaC, GitHub Actions CI/CD, and SRE observability.",
            ["AWS", "Kubernetes", "Terraform", "CI/CD", "GitHub Actions", "DevOps", "Linux"],
        )
        self.assertEqual(hybrid_cloud.role_family, "Cloud Computing")
        self.assertEqual(hybrid_cloud.secondary_role_family, "DevOps")

    def test_external_holdout_and_audit_benchmark_integrity(self) -> None:
        holdout_path = REPO_ROOT / "tests" / "backend" / "jm3_stage2_external_holdout.json"
        bench_path = REPO_ROOT / "tests" / "backend" / "jm3_stage2_audit_benchmark.json"
        self.assertTrue(holdout_path.exists())
        self.assertTrue(bench_path.exists())

        holdout = json.loads(holdout_path.read_text(encoding="utf-8"))
        anti = holdout["anti_leakage_audit"]
        self.assertTrue(anti["passed"])
        self.assertEqual(anti["company_overlaps_with_db"], 0)
        self.assertEqual(anti["url_overlaps_with_db"], 0)
        self.assertLess(anti["max_db_5shingle_jaccard"], anti["jaccard_threshold"])

        bench = json.loads(bench_path.read_text(encoding="utf-8"))
        self.assertEqual(len(bench["jobs"]), 24)
        self.assertEqual(len({j["company"] for j in bench["jobs"]}), 24)
        for j in bench["jobs"]:
            self.assertEqual(j["label_provenance"], "single_engineer_audited_reference")

        self.assertEqual(len(bench["queries"]), 18)
        fams = {q["target_role_family"] for q in bench["queries"]}
        sens = {q["seniority"] for q in bench["queries"]}
        self.assertEqual(
            fams,
            {
                "Software Engineering",
                "AI & Machine Learning",
                "Data Science",
                "Data Analytics",
                "Cloud Computing",
                "DevOps",
            },
        )
        self.assertEqual(sens, {"Entry", "Mid", "Senior"})
        for q in bench["queries"]:
            self.assertEqual(q["profile_provenance"], "synthetic_candidate_profile")

        from app.services.matching.skill_intelligence import JobSkillProfile

        for trap in bench["non_equivalence_traps"]:
            prof = JobSkillProfile(
                required_skills=[trap["job_required"]],
                preferred_skills=[],
                required_skills_source="structured_field",
            )
            res = compare_skills(
                [trap["resume_skill"]], prof, normalize_fn=normalize_skill_list_v2
            )
            self.assertEqual(res.matched_required, [])


if __name__ == "__main__":
    unittest.main()
