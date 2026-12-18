"""
Frozen Single-Shot Stage 3 Evaluation Harness for CareerLens AI (JM-3 Stage 3).

Compares JM-1 baseline vs JM-3 Stage 2 weights (ablation baseline) vs JM-3 Stage 3
(`jm3-stage3-v1` / `v2.2-esco-onet`) strictly across:
1. `test_stage3_independent_v3`: 36 real untouched Arbeitnow jobs across 36 distinct
   companies + 30 synthetic candidate profiles (including explicit date-less unknown
   seniority profiles and overqualified/underqualified negatives).
2. `external_holdout_arbeitnow_v2`: Stage 2 regression check (24 companies, 18 queries).
3. Stage 1 `dev` and `val` reference gaps (`consumed_test_v1` excluded from tuning).

Zero model fine-tuning; zero writes to PostgreSQL.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
import json
import math
from pathlib import Path
import sys
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
TESTS_BACKEND_DIR = REPO_ROOT / "tests" / "backend"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for p in (BACKEND_DIR, TESTS_BACKEND_DIR, SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from eval_jm3_stage2 import (  # noqa: E402
    _bootstrap_ci,
    _load_split_jobs,
    _mrr,
    _ndcg_at_k,
    _precision_at_k,
    _prf,
    _recall_at_k,
)
from eval_jm3_stage2_audit import _wilson_ci  # noqa: E402
from build_jm3_stage3_test_split import verify_stage3_split_integrity  # noqa: E402
from app.services.job_ingestion_service import classify_tech_category  # noqa: E402
from app.services.matching.bm25_matcher import build_bm25_index, score_with_bm25_index  # noqa: E402
from app.services.matching.config import (  # noqa: E402
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_SCORING_WEIGHTS,
    JM3_SCORING_WEIGHTS,
    JM3_SKILL_TAXONOMY_VERSION,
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
from app.services.matching.skill_intelligence import (  # noqa: E402
    JobSkillProfile,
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
)
from app.services.matching.text_preprocessing import (  # noqa: E402
    build_job_bm25_text,
    build_job_semantic_text,
    build_resume_bm25_query,
    build_resume_semantic_text,
    clean_job_text,
)

HOLDOUT_DATASET_PATH = TESTS_BACKEND_DIR / "jm3_stage2_external_holdout.json"
STAGE2_AUDIT_BENCH_PATH = TESTS_BACKEND_DIR / "jm3_stage2_audit_benchmark.json"
STAGE3_BENCH_PATH = TESTS_BACKEND_DIR / "jm3_stage3_test_benchmark.json"
SPLITS_PATH = TESTS_BACKEND_DIR / "jm3_stage2_splits.json"
STAGE2_REF_BENCH_PATH = TESTS_BACKEND_DIR / "jm3_stage2_eval_benchmark.json"

STAGE2_WEIGHTS = ScoringWeights(skill=0.45, semantic=0.30, keyword=0.15, occupation=0.10, seniority=0.0)


def _eval_skill_extraction(bench_jobs: list[dict[str, Any]], raw_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for engine in ("jm1", "jm3"):
        req_tp = req_fp = req_fn = 0
        pref_tp = pref_fp = pref_fn = 0
        comb_tp = comb_fp = comb_fn = 0
        per_job_f1: list[float] = []
        by_family: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"n_jobs": 0, "tp": 0, "fp": 0, "fn": 0, "job_f1s": []}
        )
        failures: list[dict[str, Any]] = []

        for ref in bench_jobs:
            job = raw_by_id[ref["id"]]
            cleaned = clean_job_text(job["description"])
            gold_req = {s.lower() for s in ref["gold_required_skills"]}
            gold_pref = {s.lower() for s in ref["gold_preferred_skills"]} - gold_req
            gold_comb = gold_req | gold_pref

            prof = (
                extract_job_skill_requirements([], cleaned)
                if engine == "jm1"
                else extract_job_skill_requirements_v2([], cleaned)
            )
            pred_req = {s.lower() for s in prof.required_skills}
            pred_pref = {s.lower() for s in prof.preferred_skills} - pred_req
            pred_comb = pred_req | pred_pref

            r_tp, r_fp, r_fn = len(pred_req & gold_req), len(pred_req - gold_req), len(gold_req - pred_req)
            p_tp, p_fp, p_fn = len(pred_pref & gold_pref), len(pred_pref - gold_pref), len(gold_pref - pred_pref)
            c_tp, c_fp, c_fn = len(pred_comb & gold_comb), len(pred_comb - gold_comb), len(gold_comb - pred_comb)
            req_tp += r_tp
            req_fp += r_fp
            req_fn += r_fn
            pref_tp += p_tp
            pref_fp += p_fp
            pref_fn += p_fn
            comb_tp += c_tp
            comb_fp += c_fp
            comb_fn += c_fn

            jf1 = _prf(c_tp, c_fp, c_fn)["f1"] if (gold_comb or pred_comb) else 1.0
            per_job_f1.append(jf1)
            fam = ref["gold_role_family"]
            fb = by_family[fam]
            fb["n_jobs"] += 1
            fb["tp"] += c_tp
            fb["fp"] += c_fp
            fb["fn"] += c_fn
            fb["job_f1s"].append(jf1)

            if r_fp or r_fn or p_fp or p_fn:
                failures.append(
                    {
                        "job_id": ref["id"],
                        "company": job["company"],
                        "title": job["title"],
                        "req_fp": sorted(pred_req - gold_req),
                        "req_fn": sorted(gold_req - pred_req),
                        "pref_fp": sorted(pred_pref - gold_pref),
                        "pref_fn": sorted(gold_pref - pred_pref),
                    }
                )

        per_family_out = {
            fam: {
                "n_jobs": fb["n_jobs"],
                **_prf(fb["tp"], fb["fp"], fb["fn"]),
                "macro_f1": round(sum(fb["job_f1s"]) / max(1, len(fb["job_f1s"])), 4),
            }
            for fam, fb in sorted(by_family.items())
        }
        out[engine] = {
            "n_jobs": len(bench_jobs),
            "required": _prf(req_tp, req_fp, req_fn),
            "preferred": _prf(pref_tp, pref_fp, pref_fn),
            "combined": _prf(comb_tp, comb_fp, comb_fn),
            "macro_combined_f1": round(sum(per_job_f1) / max(1, len(per_job_f1)), 4),
            "macro_combined_f1_ci95": _bootstrap_ci(per_job_f1),
            "per_family_combined": per_family_out,
            "failure_cases": failures,
        }
    return out


def _eval_occupation(bench_jobs: list[dict[str, Any]], raw_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    all_labels = [
        "Software Engineering",
        "AI & Machine Learning",
        "Data Science",
        "Data Analytics",
        "Cloud Computing",
        "DevOps",
        "Unknown / Uncertain",
    ]
    out: dict[str, Any] = {}
    for engine in ("jm1", "jm3"):
        correct = uncertain = 0
        per_class = {lbl: {"tp": 0, "fp": 0, "fn": 0, "support": 0} for lbl in all_labels}
        failures: list[dict[str, Any]] = []
        secondary_used: list[dict[str, Any]] = []

        for ref in bench_jobs:
            job = raw_by_id[ref["id"]]
            gold = ref["gold_role_family"]
            cleaned = clean_job_text(job["description"])
            per_class[gold]["support"] += 1

            if engine == "jm1":
                pred = classify_tech_category(job["title"], categories=job.get("tags") or [], description=job["description"])
                sec = None
            else:
                prof = extract_job_skill_requirements_v2([], cleaned)
                occ = classify_job_occupation(
                    job["title"], cleaned, [*prof.required_skills, *prof.preferred_skills, *prof.mentioned_skills]
                )
                pred = occ.role_family
                sec = occ.secondary_role_family
                if occ.is_uncertain:
                    uncertain += 1
                if sec is not None:
                    secondary_used.append({"job_id": ref["id"], "title": job["title"], "primary": pred, "secondary": sec, "gold": gold})

            if pred == gold:
                correct += 1
                per_class[gold]["tp"] += 1
            else:
                per_class[gold]["fn"] += 1
                if pred in per_class:
                    per_class[pred]["fp"] += 1
                failures.append({"job_id": ref["id"], "company": job["company"], "title": job["title"], "gold": gold, "pred": pred, "secondary": sec})

        per_family: dict[str, Any] = {}
        mp: list[float] = []
        mr: list[float] = []
        mf1: list[float] = []
        for lbl in all_labels:
            c = per_class[lbl]
            m = _prf(c["tp"], c["fp"], c["fn"])
            m["support"] = c["support"]
            m["recall_ci95_wilson"] = _wilson_ci(c["tp"], c["support"])
            per_family[lbl] = m
            if c["support"] > 0:
                mp.append(m["precision"])
                mr.append(m["recall"])
                mf1.append(m["f1"])

        n = len(bench_jobs)
        out[engine] = {
            "n_jobs": n,
            "correct": correct,
            "accuracy": round(correct / max(1, n), 4),
            "accuracy_ci95_wilson": _wilson_ci(correct, n),
            "macro_precision": round(sum(mp) / max(1, len(mp)), 4),
            "macro_recall": round(sum(mr) / max(1, len(mr)), 4),
            "macro_f1": round(sum(mf1) / max(1, len(mf1)), 4),
            "uncertain_count": uncertain,
            "per_family": per_family,
            "secondary_role_family_predictions": secondary_used,
            "misclassified": failures,
        }
    return out


def _eval_seniority(
    bench_jobs: list[dict[str, Any]],
    queries: list[dict[str, Any]],
    raw_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    tiers = ["intern", "entry", "mid", "senior", "lead_staff", "unknown"]

    def _run_bucket(items: list[tuple[str, str, Any]]) -> dict[str, Any]:
        counts = {t: {"tp": 0, "fp": 0, "fn": 0, "support": 0} for t in tiers}
        correct = unknown_pred = years_hallucinated_on_unknown = 0
        misses: list[dict[str, Any]] = []
        for item_id, gold_tier, pred_prof in items:
            counts[gold_tier]["support"] += 1
            pred_tier = pred_prof.tier
            if pred_prof.is_uncertain:
                unknown_pred += 1
            if gold_tier == "unknown" and pred_prof.years_min is not None:
                years_hallucinated_on_unknown += 1
            if pred_tier == gold_tier:
                correct += 1
                counts[gold_tier]["tp"] += 1
            else:
                counts[gold_tier]["fn"] += 1
                if pred_tier in counts:
                    counts[pred_tier]["fp"] += 1
                misses.append({"id": item_id, "gold": gold_tier, "pred": pred_tier, "years_min": pred_prof.years_min, "evidence": list(pred_prof.evidence)})

        per_tier: dict[str, Any] = {}
        mf1: list[float] = []
        for t in tiers:
            c = counts[t]
            m = _prf(c["tp"], c["fp"], c["fn"])
            m["support"] = c["support"]
            m["recall_ci95_wilson"] = _wilson_ci(c["tp"], c["support"])
            per_tier[t] = m
            if c["support"] > 0:
                mf1.append(m["f1"])
        n = len(items)
        return {
            "n": n,
            "correct": correct,
            "accuracy": round(correct / max(1, n), 4),
            "accuracy_ci95_wilson": _wilson_ci(correct, n),
            "macro_f1": round(sum(mf1) / max(1, len(mf1)), 4),
            "unknown_predicted_count": unknown_pred,
            "years_hallucinated_on_gold_unknown": years_hallucinated_on_unknown,
            "per_tier": per_tier,
            "misclassified": misses,
        }

    job_items = [
        (
            f"{ref['id']} ({raw_by_id[ref['id']]['title']})",
            ref["gold_seniority_tier"],
            classify_job_seniority(
                raw_by_id[ref["id"]]["title"],
                raw_by_id[ref["id"]].get("experience_level"),
                clean_job_text(raw_by_id[ref["id"]]["description"]),
            ),
        )
        for ref in bench_jobs
    ]
    resume_items = [
        (
            q["query_id"],
            q["gold_seniority_tier"],
            classify_resume_seniority(
                q["extracted_text"],
                {
                    "professional_summary": q["summary"],
                    "education": q.get("education", []),
                    "work_experience": q.get("work_experience", []),
                    "technical_skills": q["skills"],
                },
                reference_date=date(2026, 12, 16),
            ),
        )
        for q in queries
    ]
    return {
        "jobs": _run_bucket(job_items),
        "resumes": _run_bucket(resume_items),
    }


def _eval_matching_pool(
    bench_jobs: list[dict[str, Any]],
    queries: list[dict[str, Any]],
    raw_by_id: dict[str, dict[str, Any]],
    semantic_matcher: SemanticMatcher,
    *,
    stage_label: str,
) -> dict[str, Any]:
    pool_jobs = [raw_by_id[ref["id"]] for ref in bench_jobs]
    ref_by_id = {ref["id"]: ref for ref in bench_jobs}

    jm1_profs: dict[str, JobSkillProfile] = {}
    jm1_corpus: list[str] = []
    jm1_sem_in: list[tuple[str, str]] = []

    jm3_artifacts: dict[str, tuple[Any, Any, Any]] = {}
    jm3_corpus: list[str] = []
    jm3_sem_in: list[tuple[str, str]] = []

    for job in pool_jobs:
        jid = job["id"]
        cleaned = clean_job_text(job["description"])
        p1 = extract_job_skill_requirements([], cleaned)
        jm1_profs[jid] = p1
        jm1_corpus.append(build_job_bm25_text(title=job["title"], company=job["company"], location=job.get("location"), employment_type=job.get("employment_type"), experience_level=job.get("experience_level"), required_skills=p1.required_skills, preferred_skills=p1.preferred_skills, cleaned_description=cleaned))
        jm1_sem_in.append((jid, build_job_semantic_text(title=job["title"], employment_type=job.get("employment_type"), experience_level=job.get("experience_level"), required_skills=p1.required_skills, preferred_skills=p1.preferred_skills, cleaned_description=cleaned)))

        p3 = extract_job_skill_requirements_v2([], cleaned)
        occ3 = classify_job_occupation(job["title"], cleaned, [*p3.required_skills, *p3.preferred_skills, *p3.mentioned_skills])
        sen3 = classify_job_seniority(job["title"], job.get("experience_level"), cleaned)
        jm3_artifacts[jid] = (p3, occ3, sen3)
        jm3_corpus.append(build_job_bm25_text(title=job["title"], company=job["company"], location=job.get("location"), employment_type=job.get("employment_type"), experience_level=job.get("experience_level"), required_skills=p3.required_skills, preferred_skills=p3.preferred_skills, cleaned_description=cleaned))
        jm3_sem_in.append((jid, build_job_semantic_text(title=job["title"], employment_type=job.get("employment_type"), experience_level=job.get("experience_level"), required_skills=p3.required_skills, preferred_skills=p3.preferred_skills, cleaned_description=cleaned)))

    jm1_bm25 = build_bm25_index(jm1_corpus)
    jm3_bm25 = build_bm25_index(jm3_corpus)

    mode_defs = [
        ("jm1_skill_only", "jm1", ScoringWeights(1.0, 0.0, 0.0), False, False),
        ("jm1_hybrid_degraded", "jm1", DEFAULT_SCORING_WEIGHTS, False, False),
        ("jm1_hybrid_full", "jm1", DEFAULT_SCORING_WEIGHTS, True, False),
        ("jm3_v21_hybrid_degraded", "jm3_v21", STAGE2_WEIGHTS, False, False),
        ("jm3_v21_hybrid_full", "jm3_v21", STAGE2_WEIGHTS, True, False),
        ("jm3_stage3_skill_only", "jm3_s3", ScoringWeights(1.0, 0.0, 0.0), False, True),
        ("jm3_stage3_hybrid_degraded", "jm3_s3", JM3_SCORING_WEIGHTS, False, True),
        ("jm3_stage3_hybrid_full", "jm3_s3", JM3_SCORING_WEIGHTS, True, True),
    ]

    reports: dict[str, Any] = {}
    for mname, variant, weights, use_sem, use_s3 in mode_defs:
        p3_l: list[float] = []
        r3_l: list[float] = []
        mrr_l: list[float] = []
        ndcg3_l: list[float] = []
        top1_l: list[float] = []
        neg_tot = neg_rej = out_of_scope_top3 = senior_to_intern_top3 = 0
        by_family: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        by_sen: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        q_logs: list[dict[str, Any]] = []

        for q in queries:
            struct = {
                "technical_skills": q["skills"],
                "professional_summary": q["summary"],
                "education": q.get("education", []),
                "work_experience": q.get("work_experience", []),
            }
            if variant == "jm1":
                r_skills = extract_resume_skills(q["extracted_text"], struct)
                r_occ, r_sen = None, None
                norm_fn = normalize_skill_list
                bm25_idx = jm1_bm25
                sem_in = jm1_sem_in
            else:
                r_skills = extract_resume_skills_v2(q["extracted_text"], struct)
                r_occ = classify_resume_occupation(q["extracted_text"], struct, r_skills)
                r_sen = (
                    classify_resume_seniority(q["extracted_text"], struct, reference_date=date(2026, 12, 16))
                    if use_s3
                    else None
                )
                norm_fn = normalize_skill_list_v2
                bm25_idx = jm3_bm25
                sem_in = jm3_sem_in

            r_sem = build_resume_semantic_text(q["extracted_text"], struct, r_skills)
            r_bm25 = build_resume_bm25_query(q["extracted_text"], struct, r_skills)
            bm25_res = score_with_bm25_index(r_bm25, bm25_idx)
            sem_res = semantic_matcher.score_jobs(r_sem, sem_in, include_semantic=True) if use_sem else None

            scored: list[tuple[float, float, float, str]] = []
            for idx, job in enumerate(pool_jobs):
                jid = job["id"]
                if variant == "jm1":
                    prof = jm1_profs[jid]
                    occ_sc, occ_note, sen_sc, sen_note, rel_notes = None, None, None, None, None
                else:
                    prof, j_occ, j_sen = jm3_artifacts[jid]
                    occ_sc, occ_note = compute_occupation_alignment(r_occ, j_occ)
                    if use_s3 and r_sen is not None:
                        sen_sc, sen_note = compute_seniority_alignment(r_sen, j_sen)
                    else:
                        sen_sc, sen_note = None, None
                    rel_notes = get_related_resume_skills([], r_skills) if use_s3 else None

                sk_res = compare_skills(
                    r_skills,
                    prof,
                    required_subweight=REQUIRED_SKILL_SUBWEIGHT,
                    preferred_subweight=PREFERRED_SKILL_SUBWEIGHT,
                    normalize_fn=norm_fn,
                )
                if use_s3:
                    rel_notes = get_related_resume_skills(sk_res.missing_required, r_skills)
                hyb = compute_hybrid_score(
                    skill_result=sk_res,
                    job_profile=prof,
                    semantic_score=sem_res.scores.get(jid) if sem_res else None,
                    keyword_score=bm25_res.scores[idx],
                    has_resume_signal=True,
                    has_resume_skills=bool(r_skills),
                    has_job_signal=True,
                    job_experience_level=job.get("experience_level"),
                    degraded_mode=(not use_sem) or (sem_res is not None and not sem_res.available),
                    degraded_reason="Semantic disabled." if not use_sem else None,
                    weights=weights,
                    occupation_score=occ_sc,
                    occupation_explanation=occ_note,
                    seniority_score=sen_sc,
                    seniority_explanation=sen_note,
                    apply_calibration=use_s3,
                    related_resume_skills=rel_notes,
                )
                scored.append(
                    (
                        hyb.overall_score if hyb.overall_score is not None else -1.0,
                        hyb.skill_score if hyb.skill_score is not None else -1.0,
                        hyb.keyword_score if hyb.keyword_score is not None else -1.0,
                        jid,
                    )
                )

            scored.sort(key=lambda x: (-x[0], -x[1], -x[2], x[3]))
            ranked_ids = [x[3] for x in scored]
            rel_map: dict[str, int] = q["relevances"]

            p3 = _precision_at_k(ranked_ids, rel_map, 3)
            r3 = _recall_at_k(ranked_ids, rel_map, 3)
            mrr_v = _mrr(ranked_ids, rel_map)
            ndcg3 = _ndcg_at_k(ranked_ids, rel_map, 3)
            top1 = 1.0 if rel_map.get(ranked_ids[0], 0) >= 2 else 0.0

            p3_l.append(p3)
            r3_l.append(r3)
            mrr_l.append(mrr_v)
            ndcg3_l.append(ndcg3)
            top1_l.append(top1)

            top3 = ranked_ids[:3]
            q_sen_tier = q.get("gold_seniority_tier") or q.get("seniority", "").lower()
            for neg_id in q.get("difficult_negatives", []):
                neg_tot += 1
                if neg_id not in top3:
                    neg_rej += 1
            for top_jid in top3:
                ref_j = ref_by_id[top_jid]
                if ref_j["gold_role_family"] == "Unknown / Uncertain":
                    out_of_scope_top3 += 1
                if q_sen_tier in {"senior", "lead_staff"} and ref_j.get("gold_seniority_tier") == "intern":
                    senior_to_intern_top3 += 1

            fam = q["target_role_family"]
            for bucket in (by_family[fam], by_sen[q_sen_tier]):
                bucket["p3"].append(p3)
                bucket["r3"].append(r3)
                bucket["mrr"].append(mrr_v)
                bucket["ndcg3"].append(ndcg3)
                bucket["top1"].append(top1)

            q_logs.append(
                {
                    "query_id": q["query_id"],
                    "target_role_family": fam,
                    "gold_seniority_tier": q_sen_tier,
                    "top1_title": raw_by_id[ranked_ids[0]]["title"],
                    "top1_rel": rel_map.get(ranked_ids[0], 0),
                    "top1_score": scored[0][0],
                    "ndcg_at_3": round(ndcg3, 4),
                    "mrr": round(mrr_v, 4),
                    "top3_titles": [raw_by_id[j]["title"] for j in top3],
                }
            )

        fam_out = {
            fam: {
                "n_queries": len(vals["ndcg3"]),
                "mean_ndcg_at_3": round(sum(vals["ndcg3"]) / len(vals["ndcg3"]), 4),
                "mean_p_at_3": round(sum(vals["p3"]) / len(vals["p3"]), 4),
                "mean_r_at_3": round(sum(vals["r3"]) / len(vals["r3"]), 4),
                "mean_mrr": round(sum(vals["mrr"]) / len(vals["mrr"]), 4),
                "top1_hit_rate": round(sum(vals["top1"]) / len(vals["top1"]), 4),
                "ndcg_at_3_ci95": _bootstrap_ci(vals["ndcg3"]),
            }
            for fam, vals in sorted(by_family.items())
        }
        sen_out = {
            st: {
                "n_queries": len(vals["ndcg3"]),
                "mean_ndcg_at_3": round(sum(vals["ndcg3"]) / len(vals["ndcg3"]), 4),
                "mean_mrr": round(sum(vals["mrr"]) / len(vals["mrr"]), 4),
                "top1_hit_rate": round(sum(vals["top1"]) / len(vals["top1"]), 4),
                "ndcg_at_3_ci95": _bootstrap_ci(vals["ndcg3"]),
            }
            for st, vals in sorted(by_sen.items())
        }

        n_q = max(1, len(queries))
        reports[mname] = {
            "stage_label": stage_label,
            "n_queries": len(queries),
            "precision_at_3": round(sum(p3_l) / n_q, 4),
            "recall_at_3": round(sum(r3_l) / n_q, 4),
            "mrr": round(sum(mrr_l) / n_q, 4),
            "ndcg_at_3": round(sum(ndcg3_l) / n_q, 4),
            "top1_hit_rate": round(sum(top1_l) / n_q, 4),
            "ndcg_at_3_ci95": _bootstrap_ci(ndcg3_l),
            "mrr_ci95": _bootstrap_ci(mrr_l),
            "difficult_negative_rejection_rate": round(neg_rej / max(1, neg_tot), 4),
            "difficult_negative_counts": f"{neg_rej}/{neg_tot}",
            "out_of_scope_top3_intrusions": out_of_scope_top3,
            "senior_to_intern_top3_inversions": senior_to_intern_top3,
            "by_family": fam_out,
            "by_seniority": sen_out,
            "failures_top1_miss": [row for row in q_logs if row["top1_rel"] < 2],
        }
    return reports


def _eval_traps_and_related(traps: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for engine, norm_fn in (("jm1", normalize_skill_list), ("jm3_stage3", normalize_skill_list_v2)):
        passed = 0
        violations = []
        for t in traps:
            prof = JobSkillProfile(required_skills=[t["job_required"]], preferred_skills=[], required_skills_source="structured_field")
            comp = compare_skills([t["resume_skill"]], prof, normalize_fn=norm_fn)
            if not comp.matched_required:
                passed += 1
            else:
                violations.append(t)
        out[engine] = {"passed": passed, "total": len(traps), "pass_rate": round(passed / max(1, len(traps)), 4), "violations": violations}

    # Verify related_skills gives ZERO exact match credit
    rel_prof = JobSkillProfile(required_skills=["PostgreSQL", "FastAPI"], preferred_skills=[], required_skills_source="structured_field")
    rel_comp = compare_skills(["MySQL", "Django"], rel_prof, normalize_fn=normalize_skill_list_v2)
    rel_notes = get_related_resume_skills(rel_comp.missing_required, ["MySQL", "Django"])
    out["related_skills_advisory_check"] = {
        "matched_required_count": len(rel_comp.matched_required),
        "required_coverage": rel_comp.required_coverage,
        "advisory_notes_count": len(rel_notes),
        "zero_credit_enforced": rel_comp.matched_required == [] and len(rel_notes) == 2,
    }
    return out


def _eval_dev_val_summary(semantic_matcher: SemanticMatcher) -> dict[str, Any]:
    splits_payload = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    bench_payload = json.loads(STAGE2_REF_BENCH_PATH.read_text(encoding="utf-8"))
    summary: dict[str, Any] = {}
    for sp in ("dev", "val"):
        job_ids = splits_payload["splits"][sp]["job_ids"]
        raw_by_id = _load_split_jobs(job_ids)
        pool = [raw_by_id[jid] for jid in job_ids if jid in raw_by_id]
        queries = [q for q in bench_payload["matching_queries"] if q["split"] == sp]
        # Adapt to common shape
        adapted_bench_jobs = [
            {
                "id": r["job_id"],
                "gold_role_family": r["gold_role_family"],
                "gold_seniority_tier": "unknown",
                "gold_required_skills": r["gold_required_skills"],
                "gold_preferred_skills": r["gold_preferred_skills"],
            }
            for r in bench_payload["reference_jobs"]
            if r["split"] == sp
        ]
        adapted_queries = [
            {
                "query_id": q["id"],
                "target_role_family": q["target_role_family"],
                "gold_seniority_tier": q.get("experience_level", "Mid").lower(),
                "summary": q.get("summary", ""),
                "skills": q.get("structured_analysis", {}).get("technical_skills", []),
                "work_experience": q.get("structured_analysis", {}).get("work_experience", []),
                "education": q.get("structured_analysis", {}).get("education", []),
                "extracted_text": q["resume_text"],
                "relevances": q["relevance"],
                "difficult_negatives": [],
            }
            for q in queries
        ]
        pool_adapted = [{**j, "gold_role_family": "Unknown / Uncertain"} for j in pool]
        # Build matching over full split pool
        jm3_art = {}
        jm3_corp = []
        jm3_sem = []
        jm1_profs = {}
        jm1_corp = []
        jm1_sem = []
        for j in pool:
            c = j["cleaned_description"]
            p1 = extract_job_skill_requirements([], c)
            jm1_profs[j["id"]] = p1
            jm1_corp.append(build_job_bm25_text(title=j["title"], company=j["company"], location=j["location"], employment_type=j["employment_type"], experience_level=j["experience_level"], required_skills=p1.required_skills, preferred_skills=p1.preferred_skills, cleaned_description=c))
            jm1_sem.append((j["id"], build_job_semantic_text(title=j["title"], employment_type=j["employment_type"], experience_level=j["experience_level"], required_skills=p1.required_skills, preferred_skills=p1.preferred_skills, cleaned_description=c)))
            p3 = extract_job_skill_requirements_v2(j["required_skills"], c)
            o3 = classify_job_occupation(j["title"], c, [*p3.required_skills, *p3.preferred_skills, *p3.mentioned_skills])
            s3 = classify_job_seniority(j["title"], j["experience_level"], c)
            jm3_art[j["id"]] = (p3, o3, s3)
            jm3_corp.append(build_job_bm25_text(title=j["title"], company=j["company"], location=j["location"], employment_type=j["employment_type"], experience_level=j["experience_level"], required_skills=p3.required_skills, preferred_skills=p3.preferred_skills, cleaned_description=c))
            jm3_sem.append((j["id"], build_job_semantic_text(title=j["title"], employment_type=j["employment_type"], experience_level=j["experience_level"], required_skills=p3.required_skills, preferred_skills=p3.preferred_skills, cleaned_description=c)))

        bm25_idx = build_bm25_index(jm3_corp)
        bm25_idx1 = build_bm25_index(jm1_corp)
        nd_s3, nd_v21, nd_jm1, mrr_s3 = [], [], [], []
        for q in adapted_queries:
            struct = {"technical_skills": q["skills"], "professional_summary": q["summary"], "work_experience": q["work_experience"], "education": q["education"]}
            r_sk1 = extract_resume_skills(q["extracted_text"], struct)
            r_sk3 = extract_resume_skills_v2(q["extracted_text"], struct)
            r_occ = classify_resume_occupation(q["extracted_text"], struct, r_sk3)
            r_sen = classify_resume_seniority(q["extracted_text"], struct, reference_date=date(2026, 12, 16))
            sem3 = semantic_matcher.score_jobs(build_resume_semantic_text(q["extracted_text"], struct, r_sk3), jm3_sem, include_semantic=True)
            sem1 = semantic_matcher.score_jobs(build_resume_semantic_text(q["extracted_text"], struct, r_sk1), jm1_sem, include_semantic=True)
            kw3 = score_with_bm25_index(build_resume_bm25_query(q["extracted_text"], struct, r_sk3), bm25_idx)
            kw1 = score_with_bm25_index(build_resume_bm25_query(q["extracted_text"], struct, r_sk1), bm25_idx1)

            for sc_list, w, use_s3, sem_r, kw_r, pro_map, sk_r, nfn in (
                (nd_jm1, DEFAULT_SCORING_WEIGHTS, False, sem1, kw1, jm1_profs, r_sk1, normalize_skill_list),
                (nd_v21, STAGE2_WEIGHTS, False, sem3, kw3, jm3_art, r_sk3, normalize_skill_list_v2),
                (nd_s3, JM3_SCORING_WEIGHTS, True, sem3, kw3, jm3_art, r_sk3, normalize_skill_list_v2),
            ):
                ranked_buf = []
                for idx, j in enumerate(pool):
                    jid = j["id"]
                    if isinstance(pro_map[jid], tuple):
                        prof, jo, js = pro_map[jid]
                        oc, on = compute_occupation_alignment(r_occ, jo)
                        sc, sn = compute_seniority_alignment(r_sen, js) if use_s3 else (None, None)
                    else:
                        prof = pro_map[jid]
                        oc = on = sc = sn = None
                    skr = compare_skills(sk_r, prof, required_subweight=REQUIRED_SKILL_SUBWEIGHT, preferred_subweight=PREFERRED_SKILL_SUBWEIGHT, normalize_fn=nfn)
                    hyb = compute_hybrid_score(skill_result=skr, job_profile=prof, semantic_score=sem_r.scores.get(jid), keyword_score=kw_r.scores[idx], has_resume_signal=True, has_resume_skills=bool(sk_r), has_job_signal=True, job_experience_level=j["experience_level"], degraded_mode=False, degraded_reason=None, weights=w, occupation_score=oc, occupation_explanation=on, seniority_score=sc, seniority_explanation=sn, apply_calibration=use_s3)
                    ranked_buf.append((hyb.overall_score or -1.0, hyb.skill_score or -1.0, hyb.keyword_score or -1.0, jid))
                ranked_buf.sort(key=lambda x: (-x[0], -x[1], -x[2], x[3]))
                rids = [x[3] for x in ranked_buf]
                sc_list.append(_ndcg_at_k(rids, q["relevances"], 3))
                if use_s3:
                    mrr_s3.append(_mrr(rids, q["relevances"]))

        sk_rep = _eval_skill_extraction(adapted_bench_jobs, raw_by_id)
        occ_rep = _eval_occupation(adapted_bench_jobs, raw_by_id)
        summary[sp] = {
            "skill_n_jobs": len(adapted_bench_jobs),
            "jm3_skill_combined_f1": sk_rep["jm3"]["combined"]["f1"],
            "jm3_occ_accuracy": occ_rep["jm3"]["accuracy"],
            "matching_n_queries": len(adapted_queries),
            "jm1_hybrid_full_ndcg3": round(sum(nd_jm1) / len(nd_jm1), 4),
            "jm3_v21_hybrid_full_ndcg3": round(sum(nd_v21) / len(nd_v21), 4),
            "jm3_stage3_hybrid_full_ndcg3": round(sum(nd_s3) / len(nd_s3), 4),
            "jm3_stage3_hybrid_full_mrr": round(sum(mrr_s3) / len(mrr_s3), 4),
        }
    return summary


def run_stage3_evaluation() -> dict[str, Any]:
    t0 = time.perf_counter()
    anti_leakage = verify_stage3_split_integrity()
    holdout_data = json.loads(HOLDOUT_DATASET_PATH.read_text(encoding="utf-8"))
    raw_by_id = {j["id"]: j for j in holdout_data["jobs"]}
    s3_bench = json.loads(STAGE3_BENCH_PATH.read_text(encoding="utf-8"))
    s2_bench = json.loads(STAGE2_AUDIT_BENCH_PATH.read_text(encoding="utf-8"))

    semantic_matcher = SemanticMatcher(
        model_name=DEFAULT_EMBEDDING_MODEL,
        enabled=True,
        local_files_only=False,
        max_cache_size=2000,
    )

    s3_skills = _eval_skill_extraction(s3_bench["jobs"], raw_by_id)
    s3_occ = _eval_occupation(s3_bench["jobs"], raw_by_id)
    s3_sen = _eval_seniority(s3_bench["jobs"], s3_bench["queries"], raw_by_id)
    s3_match = _eval_matching_pool(s3_bench["jobs"], s3_bench["queries"], raw_by_id, semantic_matcher, stage_label="test_stage3_independent_v3")
    s3_traps = _eval_traps_and_related(s3_bench["non_equivalence_traps"])

    # Regression check on Stage 2 external holdout (frozen; no tuning on this split)
    s2_jobs_compat = [{**j, "gold_seniority_tier": "unknown"} for j in s2_bench["jobs"]]
    s2_queries_compat = [{**q, "gold_seniority_tier": q["seniority"].lower()} for q in s2_bench["queries"]]
    s2_reg_match = _eval_matching_pool(s2_jobs_compat, s2_queries_compat, raw_by_id, semantic_matcher, stage_label="external_holdout_arbeitnow_v2_regression")

    dev_val_summary = _eval_dev_val_summary(semantic_matcher)

    return {
        "evaluation_version": "jm3-stage3-frozen-eval-v1",
        "taxonomy_version": JM3_SKILL_TAXONOMY_VERSION,
        "scoring_weights": {
            "skill": JM3_SCORING_WEIGHTS.skill,
            "semantic": JM3_SCORING_WEIGHTS.semantic,
            "keyword": JM3_SCORING_WEIGHTS.keyword,
            "occupation": JM3_SCORING_WEIGHTS.occupation,
            "seniority": JM3_SCORING_WEIGHTS.seniority,
        },
        "anti_leakage_audit": anti_leakage,
        "provenance": s3_bench["provenance"],
        "dev_and_val_summary": dev_val_summary,
        "stage2_external_holdout_regression": {
            "n_queries": 18,
            "jm1_hybrid_full": {
                "ndcg_at_3": s2_reg_match["jm1_hybrid_full"]["ndcg_at_3"],
                "mrr": s2_reg_match["jm1_hybrid_full"]["mrr"],
                "top1_hit_rate": s2_reg_match["jm1_hybrid_full"]["top1_hit_rate"],
            },
            "jm3_v21_hybrid_full": {
                "ndcg_at_3": s2_reg_match["jm3_v21_hybrid_full"]["ndcg_at_3"],
                "mrr": s2_reg_match["jm3_v21_hybrid_full"]["mrr"],
                "top1_hit_rate": s2_reg_match["jm3_v21_hybrid_full"]["top1_hit_rate"],
            },
            "jm3_stage3_hybrid_full": {
                "ndcg_at_3": s2_reg_match["jm3_stage3_hybrid_full"]["ndcg_at_3"],
                "mrr": s2_reg_match["jm3_stage3_hybrid_full"]["mrr"],
                "top1_hit_rate": s2_reg_match["jm3_stage3_hybrid_full"]["top1_hit_rate"],
                "failures_top1_miss": s2_reg_match["jm3_stage3_hybrid_full"]["failures_top1_miss"],
            },
        },
        "test_stage3_independent_v3": {
            "skill_extraction": s3_skills,
            "occupation_classification": s3_occ,
            "seniority_classification": s3_sen,
            "matching": s3_match,
            "traps_and_related_skills": s3_traps,
        },
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run frozen JM-3 Stage 3 single-shot evaluation")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = run_stage3_evaluation()
    text_out = json.dumps(report, indent=2)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text_out, encoding="utf-8")
    print(text_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
