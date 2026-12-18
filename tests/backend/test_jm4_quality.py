"""Unit and cross-process determinism tests for JM-4 Phase 4C matching quality fixes."""

from __future__ import annotations

from datetime import date
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.matching.config import DEFAULT_SCORING_WEIGHTS, JM3_SCORING_WEIGHTS
from app.services.matching.occupation_intelligence import (
    classify_job_occupation,
    classify_resume_occupation,
    compute_occupation_alignment,
)
from app.services.matching.scoring import compute_hybrid_score
from app.services.matching.seniority_intelligence import (
    classify_job_seniority,
    classify_resume_seniority,
)
from app.services.matching.skill_intelligence import (
    JobSkillProfile,
    compare_skills,
)
from app.services.matching.taxonomy_v2 import (
    extract_job_skill_requirements_v2,
    normalize_skill_name_v2,
)


class JM4Phase4CQualityTests(unittest.TestCase):
    def test_fix1_zero_skill_confidence_damping_only_in_jm3(self) -> None:
        empty_profile = JobSkillProfile(
            required_skills=[],
            preferred_skills=[],
            required_skills_source="none",
        )
        sk_res = compare_skills(["Python", "FastAPI"], empty_profile)
        jm1_res = compute_hybrid_score(
            skill_result=sk_res,
            job_profile=empty_profile,
            semantic_score=0.50,
            keyword_score=0.40,
            has_resume_signal=True,
            has_resume_skills=True,
            has_job_signal=True,
            job_experience_level=None,
            degraded_mode=False,
            degraded_reason=None,
            weights=DEFAULT_SCORING_WEIGHTS,
            apply_calibration=False,
        )
        jm3_res = compute_hybrid_score(
            skill_result=sk_res,
            job_profile=empty_profile,
            semantic_score=0.50,
            keyword_score=0.40,
            has_resume_signal=True,
            has_resume_skills=True,
            has_job_signal=True,
            job_experience_level=None,
            degraded_mode=False,
            degraded_reason=None,
            weights=JM3_SCORING_WEIGHTS,
            occupation_score=0.10,
            occupation_explanation="Out-of-scope low occupational fit.",
            seniority_score=None,
            seniority_explanation="Seniority unknown.",
            apply_calibration=True,
        )
        self.assertIsNotNone(jm1_res.overall_score)
        self.assertIsNotNone(jm3_res.overall_score)
        # JM-1 does not damp zero-skill profiles
        self.assertEqual(
            jm1_res.overall_score,
            round((0.50 * 0.35 + 0.40 * 0.15) / (0.35 + 0.15) * 100.0, 1),
        )
        # JM-3 damps zero-skill profiles by 0.78x and reports uncertainty
        self.assertLess(float(jm3_res.overall_score or 0.0), float(jm1_res.overall_score or 0.0))
        self.assertIsNotNone(jm3_res.explanation_details)
        self.assertTrue(
            any("0.78x" in u for u in jm3_res.explanation_details.uncertainties_and_gaps)
        )

    def test_fix2_sparse_required_skills_damping_in_jm3(self) -> None:
        # Comparing 1 required skill ("Python") vs 4 required skills
        prof_1 = JobSkillProfile(["Python"], [], "description_extracted")
        prof_4 = JobSkillProfile(
            ["Python", "FastAPI", "PostgreSQL", "Docker"],
            [],
            "description_extracted",
        )
        resume_skills = ["Python", "FastAPI", "PostgreSQL", "Docker"]
        sk1 = compare_skills(resume_skills, prof_1)
        sk4 = compare_skills(resume_skills, prof_4)

        res_1 = compute_hybrid_score(
            skill_result=sk1,
            job_profile=prof_1,
            semantic_score=0.45,
            keyword_score=0.30,
            has_resume_signal=True,
            has_resume_skills=True,
            has_job_signal=True,
            job_experience_level=None,
            degraded_mode=False,
            degraded_reason=None,
            weights=JM3_SCORING_WEIGHTS,
            occupation_score=0.80,
            seniority_score=0.80,
            apply_calibration=True,
        )
        res_4 = compute_hybrid_score(
            skill_result=sk4,
            job_profile=prof_4,
            semantic_score=0.45,
            keyword_score=0.30,
            has_resume_signal=True,
            has_resume_skills=True,
            has_job_signal=True,
            job_experience_level=None,
            degraded_mode=False,
            degraded_reason=None,
            weights=JM3_SCORING_WEIGHTS,
            occupation_score=0.80,
            seniority_score=0.80,
            apply_calibration=True,
        )
        # Sparse 1-skill effective weight should be visibly lower than full 4-skill weight
        self.assertLess(res_1.effective_weights.skill, res_4.effective_weights.skill)
        self.assertTrue(any("0.65x" in line for line in res_1.explanation))
        self.assertFalse(any("confidence-damped" in line for line in res_4.explanation))

    def test_fix3_spaced_tech_tokens_and_seniority_spacing(self) -> None:
        self.assertEqual(normalize_skill_name_v2("C ++"), "C++")
        self.assertEqual(normalize_skill_name_v2("C #"), "C#")
        self.assertEqual(normalize_skill_name_v2("CI / CD"), "CI/CD")
        self.assertEqual(normalize_skill_name_v2("Node . js"), "Node.js")

        prof = extract_job_skill_requirements_v2(
            None,
            "Requirements:\n- Experience with C ++, C #, CI / CD, and Node . js services\n",
        )
        for expected in ("C++", "C#", "CI/CD", "Node.js"):
            self.assertIn(expected, prof.required_skills)

        j_sen = classify_job_seniority(
            "Full - Stack Software Engineer",
            None,
            "Requirements:\n- 5 + years of software engineering experience\n",
        )
        self.assertEqual(j_sen.tier, "senior")

        j_mid = classify_job_seniority(
            "Full - Stack Software Engineer",
            None,
            "Requirements:\n- 4 + years of software engineering experience\n",
        )
        self.assertEqual(j_mid.tier, "mid")

        r_entry = classify_resume_seniority(
            "Analytics engineer with 1 - 2 years experience in SQL and dbt.",
            {"professional_summary": "1 - 2 years experience in SQL and dbt."},
            reference_date=date(2026, 12, 16),
        )
        self.assertEqual(r_entry.tier, "entry")

    def test_fix4_student_assistant_solutions_architect_and_architecture_prose(self) -> None:
        student = classify_resume_seniority(
            "Graduate student assistant at AI lab building PyTorch pipelines.",
            {
                "professional_summary": "Graduate student assistant researching PyTorch retrieval.",
                "work_experience": [{"role": "Student Assistant", "company": "Lab", "duration": "2025 - Present"}],
            },
            reference_date=date(2026, 12, 16),
        )
        self.assertEqual(student.tier, "intern")

        sol_arch = classify_job_seniority("Solutions Architect", None, "Design cloud platforms.")
        self.assertEqual(sol_arch.tier, "senior")

        principal_arch = classify_job_seniority("Principal Cloud Architect", None, "Multi-region cloud leadership.")
        self.assertEqual(principal_arch.tier, "lead_staff")

        prose_arch = classify_resume_seniority(
            "Software developer focusing on clean backend architecture and architecting scalable APIs.",
            {"professional_summary": "Focused on clean backend architecture and scalable APIs."},
            reference_date=date(2026, 12, 16),
        )
        self.assertEqual(prose_arch.tier, "unknown")
        self.assertTrue(prose_arch.is_uncertain)

        ai_intern_occ = classify_job_occupation(
            "AI Applied Engineer Intern",
            "Support PyTorch model evaluation and FastAPI prototypes.",
            ["Python", "PyTorch", "FastAPI"],
        )
        self.assertEqual(ai_intern_occ.role_family, "AI & Machine Learning")

    def test_fix5_oos_occupation_low_fit_vs_ambiguous_neutral(self) -> None:
        resume_occ = classify_resume_occupation(
            "Backend engineer using Python, FastAPI, PostgreSQL.",
            {"technical_skills": ["Python", "FastAPI", "PostgreSQL"]},
            ["Python", "FastAPI", "PostgreSQL"],
        )
        optical = classify_job_occupation(
            "Optical Systems Engineer",
            "Design optical lenses, laser alignment, and Zemax tolerance budgets.",
            [],
        )
        self.assertTrue(optical.is_uncertain)
        self.assertTrue(optical.is_out_of_scope)
        opt_score, _ = compute_occupation_alignment(resume_occ, optical)
        self.assertEqual(opt_score, 0.10)

        ambig = classify_job_occupation("Associate Consultant", "Support enterprise teams.", [])
        self.assertTrue(ambig.is_uncertain)
        self.assertFalse(ambig.is_out_of_scope)
        ambig_score, _ = compute_occupation_alignment(resume_occ, ambig)
        self.assertIsNone(ambig_score)

    def test_fix6_cross_process_determinism_hashseed(self) -> None:
        code = (
            "import json, sys; sys.path.insert(0, 'backend'); "
            "from app.services.matching.occupation_intelligence import classify_job_occupation; "
            "desc = 'Build REST APIs, microservices, unit tests, CI/CD pipelines, Kubernetes clusters, Terraform modules, observability, system design.'; "
            "res = classify_job_occupation('Platform Software Engineer', desc, ['Python', 'Kubernetes', 'Terraform', 'Docker']); "
            "print(json.dumps({'family': res.role_family, 'evidence': list(res.evidence)}))"
        )
        outputs = []
        for seed in ("1", "42", "999"):
            env = {**os.environ, "PYTHONHASHSEED": seed}
            proc = subprocess.run(
                [sys.executable, "-c", code],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            outputs.append(json.loads(proc.stdout.strip()))
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])

    def test_non_equivalence_traps_preserved(self) -> None:
        bench = json.loads(
            (REPO_ROOT / "tests" / "backend" / "jm4_phase4c_dev_val.json").read_text(encoding="utf-8")
        )
        traps = bench["non_equivalence_traps"]
        self.assertEqual(len(traps), 14)
        for pair in traps:
            self.assertNotEqual(
                normalize_skill_name_v2(pair["a"]),
                normalize_skill_name_v2(pair["b"]),
                f"Non-equivalence trap collapsed: {pair}",
            )


if __name__ == "__main__":
    unittest.main()
