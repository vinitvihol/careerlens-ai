"""
Calibrate JM-3 Stage 3 weights, semantic scaling bounds, and confidence damping
strictly on Stage 1 `dev` split, then verify generalization on `val` split.

Strict anti-leakage guarantee:
- NEVER reads or touches `consumed_test_v1` or any external holdout set.
"""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
TESTS_BACKEND_DIR = REPO_ROOT / "tests" / "backend"
for p in (BACKEND_DIR, TESTS_BACKEND_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from eval_jm3_stage2 import _load_split_jobs, _mrr, _ndcg_at_k  # noqa: E402
from app.services.matching.bm25_matcher import build_bm25_index, score_with_bm25_index  # noqa: E402
from app.services.matching.config import (  # noqa: E402
    DEFAULT_EMBEDDING_MODEL,
    PREFERRED_SKILL_SUBWEIGHT,
    REQUIRED_SKILL_SUBWEIGHT,
    ScoringWeights,
)
from app.services.matching.occupation_intelligence import (  # noqa: E402
    classify_job_occupation,
    classify_resume_occupation,
    compute_occupation_alignment,
)
from app.services.matching.scoring import compute_hybrid_score  # noqa: E402
from app.services.matching.semantic_matcher import SemanticMatcher  # noqa: E402
from app.services.matching.seniority_intelligence import (  # noqa: E402
    classify_job_seniority,
    classify_resume_seniority,
    compute_seniority_alignment,
)
from app.services.matching.skill_intelligence import compare_skills  # noqa: E402
from app.services.matching.taxonomy_v2 import (  # noqa: E402
    extract_job_skill_requirements_v2,
    extract_resume_skills_v2,
    normalize_skill_list_v2,
)
from app.services.matching.text_preprocessing import (  # noqa: E402
    build_job_bm25_text,
    build_job_semantic_text,
    build_resume_bm25_query,
    build_resume_semantic_text,
)

SPLITS_PATH = TESTS_BACKEND_DIR / "jm3_stage2_splits.json"
BENCHMARK_PATH = TESTS_BACKEND_DIR / "jm3_stage2_eval_benchmark.json"


def _prep_split(split_name: str, splits_payload: dict[str, Any], bench_payload: dict[str, Any], sem_matcher: SemanticMatcher) -> dict[str, Any]:
    job_ids = splits_payload["splits"][split_name]["job_ids"]
    jobs_by_id = _load_split_jobs(job_ids)
    pool_jobs = [jobs_by_id[jid] for jid in job_ids if jid in jobs_by_id]
    queries = [q for q in bench_payload["matching_queries"] if q["split"] == split_name]

    bm25_corpus: list[str] = []
    sem_inputs: list[tuple[str, str]] = []
    artifacts: dict[str, tuple[Any, Any, Any]] = {}
    for job in pool_jobs:
        prof = extract_job_skill_requirements_v2(job["required_skills"], job["cleaned_description"])
        occ = classify_job_occupation(
            job["title"], job["cleaned_description"],
            [*prof.required_skills, *prof.preferred_skills, *prof.mentioned_skills],
        )
        sen = classify_job_seniority(job["title"], job["experience_level"], job["cleaned_description"])
        artifacts[job["id"]] = (prof, occ, sen)
        bm25_corpus.append(
            build_job_bm25_text(
                title=job["title"], company=job["company"], location=job["location"],
                employment_type=job["employment_type"], experience_level=job["experience_level"],
                required_skills=prof.required_skills, preferred_skills=prof.preferred_skills,
                cleaned_description=job["cleaned_description"],
            )
        )
        sem_inputs.append(
            (
                job["id"],
                build_job_semantic_text(
                    title=job["title"], employment_type=job["employment_type"],
                    experience_level=job["experience_level"], required_skills=prof.required_skills,
                    preferred_skills=prof.preferred_skills, cleaned_description=job["cleaned_description"],
                ),
            )
        )

    bm25_idx = build_bm25_index(bm25_corpus)
    prepared_queries: list[dict[str, Any]] = []
    for q in queries:
        r_skills = extract_resume_skills_v2(q["resume_text"], q.get("structured_analysis"))
        r_occ = classify_resume_occupation(q["resume_text"], q.get("structured_analysis"), r_skills)
        r_sen = classify_resume_seniority(
            q["resume_text"], q.get("structured_analysis"), reference_date=date(2026, 12, 16)
        )
        r_sem = build_resume_semantic_text(q["resume_text"], q.get("structured_analysis"), r_skills)
        r_bm25 = build_resume_bm25_query(q["resume_text"], q.get("structured_analysis"), r_skills)
        bm25_res = score_with_bm25_index(r_bm25, bm25_idx)
        sem_res = sem_matcher.score_jobs(r_sem, sem_inputs, include_semantic=True)

        pair_cache: list[dict[str, Any]] = []
        for idx, job in enumerate(pool_jobs):
            jid = job["id"]
            prof, j_occ, j_sen = artifacts[jid]
            sk_res = compare_skills(
                r_skills, prof,
                required_subweight=REQUIRED_SKILL_SUBWEIGHT,
                preferred_subweight=PREFERRED_SKILL_SUBWEIGHT,
                normalize_fn=normalize_skill_list_v2,
            )
            occ_sc, occ_note = compute_occupation_alignment(r_occ, j_occ)
            sen_sc, sen_note = compute_seniority_alignment(r_sen, j_sen)
            pair_cache.append(
                {
                    "jid": jid,
                    "job": job,
                    "prof": prof,
                    "sk_res": sk_res,
                    "sem_raw": sem_res.scores.get(jid),
                    "kw_sc": bm25_res.scores[idx],
                    "occ_sc": occ_sc,
                    "occ_note": occ_note,
                    "sen_sc": sen_sc,
                    "sen_note": sen_note,
                    "r_skills": r_skills,
                }
            )
        prepared_queries.append({"q": q, "pairs": pair_cache})

    return {"queries": prepared_queries}


def _score_candidate(
    prep_split: dict[str, Any],
    *,
    weights: ScoringWeights,
    sem_floor: float,
    sem_ceil: float,
    pref_factor: float,
    sparse_base: float,
    apply_cal: bool,
) -> dict[str, float]:
    ndcgs: list[float] = []
    mrrs: list[float] = []
    top1s: list[float] = []
    for item in prep_split["queries"]:
        rel_map: dict[str, int] = item["q"]["relevance"]
        scored: list[tuple[float, float, float, str]] = []
        for p in item["pairs"]:
            hyb = compute_hybrid_score(
                skill_result=p["sk_res"],
                job_profile=p["prof"],
                semantic_score=p["sem_raw"],
                keyword_score=p["kw_sc"],
                has_resume_signal=True,
                has_resume_skills=bool(p["r_skills"]),
                has_job_signal=True,
                job_experience_level=p["job"]["experience_level"],
                degraded_mode=False,
                degraded_reason=None,
                weights=weights,
                occupation_score=p["occ_sc"],
                occupation_explanation=p["occ_note"],
                seniority_score=p["sen_sc"],
                seniority_explanation=p["sen_note"],
                apply_calibration=apply_cal,
                semantic_floor=sem_floor,
                semantic_ceil=sem_ceil,
                preferred_only_factor=pref_factor,
                sparse_req_base=sparse_base,
                sparse_req_step=0.15,
            )
            scored.append(
                (
                    hyb.overall_score if hyb.overall_score is not None else -1.0,
                    hyb.skill_score if hyb.skill_score is not None else -1.0,
                    hyb.keyword_score if hyb.keyword_score is not None else -1.0,
                    p["jid"],
                )
            )
        scored.sort(key=lambda x: (-x[0], -x[1], -x[2], x[3]))
        ranked = [x[3] for x in scored]
        ndcgs.append(_ndcg_at_k(ranked, rel_map, 3))
        mrrs.append(_mrr(ranked, rel_map))
        top1s.append(1.0 if rel_map.get(ranked[0], 0) >= 2 else 0.0)

    n = max(1, len(ndcgs))
    return {
        "ndcg_at_3": round(sum(ndcgs) / n, 4),
        "mrr": round(sum(mrrs) / n, 4),
        "top1": round(sum(top1s) / n, 4),
    }


def main() -> int:
    splits_payload = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    bench_payload = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    sem_matcher = SemanticMatcher(
        model_name=DEFAULT_EMBEDDING_MODEL,
        enabled=True,
        local_files_only=False,
        max_cache_size=500,
    )
    dev_prep = _prep_split("dev", splits_payload, bench_payload, sem_matcher)
    val_prep = _prep_split("val", splits_payload, bench_payload, sem_matcher)

    candidates = [
        ("stage2_v21_baseline", ScoringWeights(0.45, 0.30, 0.15, 0.10, 0.0), 0.0, 1.0, 1.0, 1.0, False),
        ("s3_w_042_025_013_012_008", ScoringWeights(0.42, 0.25, 0.13, 0.12, 0.08), 0.20, 0.78, 0.35, 0.55, True),
        ("s3_w_040_025_015_012_008", ScoringWeights(0.40, 0.25, 0.15, 0.12, 0.08), 0.20, 0.78, 0.35, 0.55, True),
        ("s3_w_044_024_012_012_008", ScoringWeights(0.44, 0.24, 0.12, 0.12, 0.08), 0.22, 0.76, 0.35, 0.55, True),
        ("s3_w_040_022_015_013_010", ScoringWeights(0.40, 0.22, 0.15, 0.13, 0.10), 0.20, 0.78, 0.35, 0.55, True),
        ("s3_w_042_023_012_013_010", ScoringWeights(0.42, 0.23, 0.12, 0.13, 0.10), 0.22, 0.76, 0.30, 0.50, True),
        ("s3_w_045_022_013_012_008", ScoringWeights(0.45, 0.22, 0.13, 0.12, 0.08), 0.22, 0.76, 0.35, 0.55, True),
        ("s3_w_042_025_013_012_008_nocal", ScoringWeights(0.42, 0.25, 0.13, 0.12, 0.08), 0.0, 1.0, 0.35, 0.55, False),
    ]

    results: list[dict[str, Any]] = []
    for name, w, fl, ce, pf, sb, cal in candidates:
        dev_m = _score_candidate(dev_prep, weights=w, sem_floor=fl, sem_ceil=ce, pref_factor=pf, sparse_base=sb, apply_cal=cal)
        val_m = _score_candidate(val_prep, weights=w, sem_floor=fl, sem_ceil=ce, pref_factor=pf, sparse_base=sb, apply_cal=cal)
        results.append(
            {
                "name": name,
                "weights": {"skill": w.skill, "semantic": w.semantic, "keyword": w.keyword, "occupation": w.occupation, "seniority": w.seniority},
                "sem_bounds": [fl, ce],
                "pref_factor": pf,
                "sparse_base": sb,
                "dev": dev_m,
                "val": val_m,
            }
        )
    print(json.dumps({"splits_calibrated_on": ["dev"], "verified_on": ["val"], "candidates": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
