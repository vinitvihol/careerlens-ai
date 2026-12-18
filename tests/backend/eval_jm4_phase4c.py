"""
Independent JM-4 Phase 4C Dev/Val Evaluation Harness (strictly separate from frozen Stage 2 & Stage 3 sets).

Measures:
- Ranking quality (NDCG@3, MRR, Top-1 Accuracy) for JM-1 vs JM-3 (hybrid & deterministic)
- Skill extraction Micro-PRF (precision, recall, F1)
- Occupation & Seniority classification accuracy
- Non-equivalence traps (14/14)
- OOS zero-skill top-3 intrusions and max/mean OOS score
- Sparse generic job top-1 intrusions (above grade-3 best match)
- Senior-to-intern top-3 inversions
"""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
TESTS_BACKEND_DIR = REPO_ROOT / "tests" / "backend"
for p in (BACKEND_DIR, TESTS_BACKEND_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from eval_jm3_stage2 import _mrr, _ndcg_at_k, _prf  # noqa: E402
from app.services.matching.bm25_matcher import build_bm25_index, score_with_bm25_index  # noqa: E402
from app.services.matching.config import (  # noqa: E402
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_SCORING_WEIGHTS,
    JM3_SCORING_WEIGHTS,
    PREFERRED_SKILL_SUBWEIGHT,
    REQUIRED_SKILL_SUBWEIGHT,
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
from app.services.matching.skill_intelligence import (  # noqa: E402
    compare_skills,
    extract_job_skill_requirements,
    extract_resume_skills,
    normalize_skill_list,
)
from app.services.matching.taxonomy_v2 import (  # noqa: E402
    extract_job_skill_requirements_v2,
    extract_resume_skills_v2,
    get_related_resume_skills,
    normalize_skill_list_v2,
    normalize_skill_name_v2,
)
from app.services.matching.text_preprocessing import (  # noqa: E402
    build_job_bm25_text,
    build_job_semantic_text,
    build_resume_bm25_query,
    build_resume_semantic_text,
    clean_job_text,
)

DATASET_PATH = TESTS_BACKEND_DIR / "jm4_phase4c_dev_val.json"
REF_DATE = date(2026, 12, 16)


def evaluate_phase4c(*, allow_semantic: bool = True) -> dict[str, Any]:
    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    jobs: list[dict[str, Any]] = data["jobs"]
    candidates: list[dict[str, Any]] = data["candidates"]
    traps: list[dict[str, str]] = data["non_equivalence_traps"]

    # 1. Skill Extraction (JM-3 v2) & Precompute Job Artifacts
    tp = fp = fn = 0
    per_job_skill_misses: list[dict[str, Any]] = []
    occ_correct = 0
    occ_total = 0
    occ_misses: list[dict[str, Any]] = []
    sen_correct = 0
    sen_total = 0
    sen_misses: list[dict[str, Any]] = []

    job_profiles_jm1 = {}
    job_profiles_jm3 = {}
    job_occ_map = {}
    job_sen_map = {}
    jm1_corpus: list[str] = []
    jm3_corpus: list[str] = []
    jm1_sem_in: list[tuple[str, str]] = []
    jm3_sem_in: list[tuple[str, str]] = []

    for job in jobs:
        jid = job["id"]
        cleaned = clean_job_text(job["description"])

        p1 = extract_job_skill_requirements([], cleaned)
        job_profiles_jm1[jid] = p1
        jm1_corpus.append(
            build_job_bm25_text(
                title=job["title"],
                company=job["company"],
                location=job.get("location"),
                employment_type=job.get("employment_type"),
                experience_level=job.get("experience_level"),
                required_skills=p1.required_skills,
                preferred_skills=p1.preferred_skills,
                cleaned_description=cleaned,
            )
        )
        jm1_sem_in.append(
            (
                jid,
                build_job_semantic_text(
                    title=job["title"],
                    employment_type=job.get("employment_type"),
                    experience_level=job.get("experience_level"),
                    required_skills=p1.required_skills,
                    preferred_skills=p1.preferred_skills,
                    cleaned_description=cleaned,
                ),
            )
        )

        p3 = extract_job_skill_requirements_v2([], cleaned)
        job_profiles_jm3[jid] = p3
        pred = set(p3.required_skills)
        exp = set(job["expected_required_skills"])
        tp += len(pred & exp)
        fp += len(pred - exp)
        fn += len(exp - pred)
        if pred != exp:
            per_job_skill_misses.append(
                {
                    "job_id": jid,
                    "title": job["title"],
                    "missing": sorted(exp - pred),
                    "extra": sorted(pred - exp),
                }
            )

        all_sk3 = [*p3.required_skills, *p3.preferred_skills, *p3.mentioned_skills]
        j_occ = classify_job_occupation(job["title"], cleaned, all_sk3)
        j_sen = classify_job_seniority(job["title"], job.get("experience_level"), cleaned)
        job_occ_map[jid] = j_occ
        job_sen_map[jid] = j_sen

        jm3_corpus.append(
            build_job_bm25_text(
                title=job["title"],
                company=job["company"],
                location=job.get("location"),
                employment_type=job.get("employment_type"),
                experience_level=job.get("experience_level"),
                required_skills=p3.required_skills,
                preferred_skills=p3.preferred_skills,
                cleaned_description=cleaned,
            )
        )
        jm3_sem_in.append(
            (
                jid,
                build_job_semantic_text(
                    title=job["title"],
                    employment_type=job.get("employment_type"),
                    experience_level=job.get("experience_level"),
                    required_skills=p3.required_skills,
                    preferred_skills=p3.preferred_skills,
                    cleaned_description=cleaned,
                ),
            )
        )

        occ_total += 1
        if j_occ.role_family == job["expected_role_family"]:
            occ_correct += 1
        else:
            occ_misses.append(
                {
                    "kind": "job",
                    "id": jid,
                    "title": job["title"],
                    "expected": job["expected_role_family"],
                    "got": j_occ.role_family,
                }
            )

        sen_total += 1
        if j_sen.tier == job["expected_seniority"]:
            sen_correct += 1
        else:
            sen_misses.append(
                {
                    "kind": "job",
                    "id": jid,
                    "title": job["title"],
                    "expected": job["expected_seniority"],
                    "got": j_sen.tier,
                    "evidence": list(j_sen.evidence),
                }
            )

    skill_prf = _prf(tp, fp, fn)

    # 2. Candidate Occupation & Seniority
    cand_occ_map = {}
    cand_sen_map = {}
    for cand in candidates:
        cid = cand["id"]
        sa = cand["structured_analysis"]
        r_text = cand["extracted_text"]
        r_skills = extract_resume_skills_v2(r_text, sa)
        c_occ = classify_resume_occupation(r_text, sa, r_skills)
        c_sen = classify_resume_seniority(r_text, sa, reference_date=REF_DATE)
        cand_occ_map[cid] = c_occ
        cand_sen_map[cid] = c_sen

        occ_total += 1
        if c_occ.role_family == cand["expected_role_family"]:
            occ_correct += 1
        else:
            occ_misses.append(
                {
                    "kind": "candidate",
                    "id": cid,
                    "name": cand["name"],
                    "expected": cand["expected_role_family"],
                    "got": c_occ.role_family,
                }
            )

        sen_total += 1
        if c_sen.tier == cand["expected_seniority"]:
            sen_correct += 1
        else:
            sen_misses.append(
                {
                    "kind": "candidate",
                    "id": cid,
                    "name": cand["name"],
                    "expected": cand["expected_seniority"],
                    "got": c_sen.tier,
                    "evidence": list(c_sen.evidence),
                }
            )

    # 3. Non-equivalence traps
    trap_passed = sum(
        1 for t in traps if normalize_skill_name_v2(t["a"]) != normalize_skill_name_v2(t["b"])
    )

    # 4. BM25 & Semantic Setup
    jm1_bm25 = build_bm25_index(jm1_corpus)
    jm3_bm25 = build_bm25_index(jm3_corpus)

    semantic_matcher = None
    semantic_available = False
    if allow_semantic:
        semantic_matcher = SemanticMatcher(model_name=DEFAULT_EMBEDDING_MODEL, enabled=True)
        # Probe once
        probe_res = semantic_matcher.score_jobs("python engineer", jm3_sem_in[:1], include_semantic=True)
        semantic_available = probe_res.available and bool(probe_res.scores)

    # 5. Evaluate Ranking across JM-1 & JM-3 (hybrid & deterministic)
    engines_to_eval = ["jm1_det", "jm3_det"]
    if semantic_available:
        engines_to_eval = ["jm1_hybrid", "jm3_hybrid"] + engines_to_eval

    oos_ids = {j["id"] for j in jobs if j.get("is_oos")}
    sparse_ids = {"p4c_job_11", "p4c_job_12"}

    ranking_metrics: dict[str, Any] = {}
    for eng in engines_to_eval:
        is_jm3 = eng.startswith("jm3")
        use_sem = eng.endswith("hybrid") and semantic_available and semantic_matcher is not None

        ndcg3_list: list[float] = []
        mrr_list: list[float] = []
        top1_hits = 0
        oos_top3_intrusions = 0
        max_oos_score = 0.0
        oos_scores: list[float] = []
        sparse_over_top_count = 0
        senior_intern_inversions = 0
        per_candidate_top3: list[dict[str, Any]] = []

        bm25_idx = jm3_bm25 if is_jm3 else jm1_bm25
        sem_in = jm3_sem_in if is_jm3 else jm1_sem_in
        norm_fn = normalize_skill_list_v2 if is_jm3 else normalize_skill_list

        for cand in candidates:
            cid = cand["id"]
            sa = cand["structured_analysis"]
            r_text = cand["extracted_text"]

            if is_jm3:
                r_skills = extract_resume_skills_v2(r_text, sa)
                r_occ = cand_occ_map[cid]
                r_sen = cand_sen_map[cid]
            else:
                r_skills = extract_resume_skills(r_text, sa)
                r_occ = None
                r_sen = None

            r_bm25 = build_resume_bm25_query(r_text, sa, r_skills)
            bm25_res = score_with_bm25_index(r_bm25, bm25_idx)

            sem_res = None
            if use_sem and semantic_matcher is not None:
                r_sem = build_resume_semantic_text(r_text, sa, r_skills)
                sem_res = semantic_matcher.score_jobs(r_sem, sem_in, include_semantic=True)

            scored_rows: list[tuple[float, dict[str, Any]]] = []
            for j_idx, job in enumerate(jobs):
                jid = job["id"]
                j_prof = job_profiles_jm3[jid] if is_jm3 else job_profiles_jm1[jid]
                sk_res = compare_skills(
                    r_skills,
                    j_prof,
                    required_subweight=REQUIRED_SKILL_SUBWEIGHT,
                    preferred_subweight=PREFERRED_SKILL_SUBWEIGHT,
                    normalize_fn=norm_fn,
                )
                rel_sk = get_related_resume_skills(sk_res.missing_required, r_skills) if is_jm3 else []

                if is_jm3 and r_occ is not None and r_sen is not None:
                    occ_score, occ_note = compute_occupation_alignment(r_occ, job_occ_map[jid])
                    sen_score, sen_note = compute_seniority_alignment(r_sen, job_sen_map[jid])
                    weights = JM3_SCORING_WEIGHTS
                else:
                    occ_score, occ_note = None, None
                    sen_score, sen_note = None, None
                    weights = DEFAULT_SCORING_WEIGHTS

                hs = compute_hybrid_score(
                    skill_result=sk_res,
                    job_profile=j_prof,
                    semantic_score=sem_res.scores.get(jid) if sem_res else None,
                    keyword_score=bm25_res.scores[j_idx],
                    has_resume_signal=bool(r_text.strip() or r_skills),
                    has_job_signal=True,
                    has_resume_skills=bool(r_skills),
                    job_experience_level=job.get("experience_level"),
                    degraded_mode=not use_sem,
                    degraded_reason=None if use_sem else "Deterministic evaluation run.",
                    weights=weights,
                    occupation_score=occ_score,
                    occupation_explanation=occ_note,
                    seniority_score=sen_score,
                    seniority_explanation=sen_note,
                    related_resume_skills=rel_sk,
                    apply_calibration=is_jm3,
                )
                score_val = float(hs.overall_score or 0.0)
                scored_rows.append((score_val, {"job_id": jid, "title": job["title"], "score": score_val}))
                if jid in oos_ids:
                    oos_scores.append(score_val)
                    if score_val > max_oos_score:
                        max_oos_score = score_val

            scored_rows.sort(key=lambda r: (-r[0], r[1]["job_id"]))
            ranked_ids = [r[1]["job_id"] for r in scored_rows]
            grades = cand["relevance_grades"]
            ndcg3_list.append(_ndcg_at_k(ranked_ids, grades, 3))
            mrr_list.append(_mrr(ranked_ids, grades))

            max_grade = max(grades.values())
            if ranked_ids and grades.get(ranked_ids[0], 0) == max_grade:
                top1_hits += 1

            top3 = ranked_ids[:3]
            oos_top3_intrusions += sum(1 for jid in top3 if jid in oos_ids)

            grade3_ids = [jid for jid, g in grades.items() if g == 3]
            if grade3_ids:
                best_g3_rank = min(ranked_ids.index(gid) for gid in grade3_ids)
                for sid in sparse_ids:
                    if ranked_ids.index(sid) < best_g3_rank:
                        sparse_over_top_count += 1

            for over_jid in cand.get("overqualified_job_ids", []):
                if over_jid in top3:
                    senior_intern_inversions += 1

            per_candidate_top3.append(
                {
                    "candidate_id": cid,
                    "top3": [
                        {
                            "job_id": r[1]["job_id"],
                            "title": r[1]["title"],
                            "score": r[1]["score"],
                            "grade": grades.get(r[1]["job_id"], 0),
                        }
                        for r in scored_rows[:3]
                    ],
                }
            )

        ranking_metrics[eng] = {
            "ndcg_at_3": round(sum(ndcg3_list) / len(ndcg3_list), 4),
            "mrr": round(sum(mrr_list) / len(mrr_list), 4),
            "top1_accuracy": round(top1_hits / len(candidates), 4),
            "oos_top3_intrusions": oos_top3_intrusions,
            "max_oos_score": round(max_oos_score, 1),
            "mean_oos_score": round(sum(oos_scores) / len(oos_scores), 2) if oos_scores else 0.0,
            "sparse_over_grade3_count": sparse_over_top_count,
            "senior_intern_top3_inversions": senior_intern_inversions,
            "per_candidate_top3": per_candidate_top3,
        }

    return {
        "dataset_id": data["metadata"]["dataset_id"],
        "semantic_available": semantic_available,
        "skill_extraction_v2": {
            **skill_prf,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "misses": per_job_skill_misses,
        },
        "occupation_accuracy": {
            "correct": occ_correct,
            "total": occ_total,
            "accuracy": round(occ_correct / occ_total, 4),
            "misses": occ_misses,
        },
        "seniority_accuracy": {
            "correct": sen_correct,
            "total": sen_total,
            "accuracy": round(sen_correct / sen_total, 4),
            "misses": sen_misses,
        },
        "non_equivalence_traps": {"passed": trap_passed, "total": len(traps)},
        "ranking": ranking_metrics,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-semantic", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    res = evaluate_phase4c(allow_semantic=not args.no_semantic)
    encoded = json.dumps(res, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
