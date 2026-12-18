"""
Frozen Stage 2 Validation & Generalization Audit Harness for JM-3 (`v2.1-esco-onet`).

Evaluates JM-1 baseline vs JM-3 `v2.1-esco-onet` on:
1. `external_holdout_arbeitnow_v2` (24 real Arbeitnow jobs across 24 distinct companies,
   0 company/near-duplicate overlap with PostgreSQL dev/val/test/baseline, plus
   18 distinct synthetic candidate profiles spanning all 6 role families x 3 seniority tiers).
2. `dev`, `val`, and historical `consumed_test_v1` reference splits from PostgreSQL.
3. All 14 non-equivalence traps (`Java` vs `JavaScript`, `React` vs `React Native`, etc.).

Reports per-family precision, recall, F1, 95% confidence intervals (Wilson & bootstrap),
exact sample counts, difficult-negative rejection rates, failure audits, and generalization gaps.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import sys
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
TESTS_BACKEND_DIR = REPO_ROOT / "tests" / "backend"
for p in (BACKEND_DIR, TESTS_BACKEND_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from eval_jm3_stage2 import (  # noqa: E402
    _bootstrap_ci,
    _mrr,
    _ndcg_at_k,
    _precision_at_k,
    _prf,
    _recall_at_k,
    run_evaluation as run_stage1_split_evaluation,
)
from app.services.job_ingestion_service import classify_tech_category  # noqa: E402
from app.services.matching.bm25_matcher import compute_bm25_scores  # noqa: E402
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
AUDIT_BENCHMARK_PATH = TESTS_BACKEND_DIR / "jm3_stage2_audit_benchmark.json"


def _wilson_ci(successes: int, total: int, z: float = 1.96) -> list[float]:
    if total <= 0:
        return [0.0, 0.0]
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def _eval_holdout_skills(
    bench_jobs: list[dict[str, Any]],
    holdout_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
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
            jid = ref["id"]
            job = holdout_by_id[jid]
            cleaned = clean_job_text(job["description"])
            gold_req = {s.lower() for s in ref["gold_required_skills"]}
            gold_pref = {s.lower() for s in ref["gold_preferred_skills"]} - gold_req
            gold_comb = gold_req | gold_pref

            if engine == "jm1":
                prof = extract_job_skill_requirements([], cleaned)
            else:
                prof = extract_job_skill_requirements_v2([], cleaned)

            pred_req = {s.lower() for s in prof.required_skills}
            pred_pref = {s.lower() for s in prof.preferred_skills} - pred_req
            pred_comb = pred_req | pred_pref

            r_tp = len(pred_req & gold_req)
            r_fp = len(pred_req - gold_req)
            r_fn = len(gold_req - pred_req)
            req_tp += r_tp
            req_fp += r_fp
            req_fn += r_fn

            p_tp = len(pred_pref & gold_pref)
            p_fp = len(pred_pref - gold_pref)
            p_fn = len(gold_pref - pred_pref)
            pref_tp += p_tp
            pref_fp += p_fp
            pref_fn += p_fn

            c_tp = len(pred_comb & gold_comb)
            c_fp = len(pred_comb - gold_comb)
            c_fn = len(gold_comb - pred_comb)
            comb_tp += c_tp
            comb_fp += c_fp
            comb_fn += c_fn

            job_f1 = _prf(c_tp, c_fp, c_fn)["f1"] if (gold_comb or pred_comb) else 1.0
            per_job_f1.append(job_f1)

            fam = ref["gold_role_family"]
            fb = by_family[fam]
            fb["n_jobs"] += 1
            fb["tp"] += c_tp
            fb["fp"] += c_fp
            fb["fn"] += c_fn
            fb["job_f1s"].append(job_f1)

            if r_fp or r_fn or p_fp or p_fn:
                failures.append(
                    {
                        "job_id": jid,
                        "company": job["company"],
                        "title": job["title"],
                        "gold_role_family": fam,
                        "req_fp": sorted(pred_req - gold_req),
                        "req_fn": sorted(gold_req - pred_req),
                        "pref_fp": sorted(pred_pref - gold_pref),
                        "pref_fn": sorted(gold_pref - pred_pref),
                    }
                )

        per_family_out: dict[str, Any] = {}
        for fam, fb in sorted(by_family.items()):
            m = _prf(fb["tp"], fb["fp"], fb["fn"])
            per_family_out[fam] = {
                "n_jobs": fb["n_jobs"],
                **m,
                "macro_f1": round(sum(fb["job_f1s"]) / max(1, len(fb["job_f1s"])), 4),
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


def _eval_holdout_occupation(
    bench_jobs: list[dict[str, Any]],
    holdout_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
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
        correct = 0
        uncertain_count = 0
        per_class = {lbl: {"tp": 0, "fp": 0, "fn": 0, "support": 0} for lbl in all_labels}
        failures: list[dict[str, Any]] = []
        secondary_hits: list[dict[str, Any]] = []

        for ref in bench_jobs:
            jid = ref["id"]
            job = holdout_by_id[jid]
            gold = ref["gold_role_family"]
            cleaned = clean_job_text(job["description"])
            per_class[gold]["support"] += 1

            if engine == "jm1":
                pred = classify_tech_category(
                    job["title"], categories=job.get("tags") or [], description=job["description"]
                )
                sec_fam = None
            else:
                prof = extract_job_skill_requirements_v2([], cleaned)
                occ = classify_job_occupation(
                    job["title"],
                    cleaned,
                    [*prof.required_skills, *prof.preferred_skills, *prof.mentioned_skills],
                )
                pred = occ.role_family
                sec_fam = occ.secondary_role_family
                if occ.is_uncertain:
                    uncertain_count += 1
                if sec_fam is not None:
                    secondary_hits.append(
                        {
                            "job_id": jid,
                            "title": job["title"],
                            "primary": pred,
                            "secondary": sec_fam,
                            "gold": gold,
                        }
                    )

            if pred == gold:
                correct += 1
                per_class[gold]["tp"] += 1
            else:
                per_class[gold]["fn"] += 1
                if pred in per_class:
                    per_class[pred]["fp"] += 1
                failures.append(
                    {
                        "job_id": jid,
                        "company": job["company"],
                        "title": job["title"],
                        "gold": gold,
                        "pred": pred,
                        "secondary_pred": sec_fam,
                    }
                )

        per_family_metrics: dict[str, Any] = {}
        macro_p: list[float] = []
        macro_r: list[float] = []
        macro_f1: list[float] = []
        for lbl in all_labels:
            c = per_class[lbl]
            m = _prf(c["tp"], c["fp"], c["fn"])
            m["support"] = c["support"]
            m["recall_ci95_wilson"] = _wilson_ci(c["tp"], c["support"])
            per_family_metrics[lbl] = m
            if c["support"] > 0:
                macro_p.append(m["precision"])
                macro_r.append(m["recall"])
                macro_f1.append(m["f1"])

        n = len(bench_jobs)
        out[engine] = {
            "n_jobs": n,
            "correct": correct,
            "accuracy": round(correct / max(1, n), 4),
            "accuracy_ci95_wilson": _wilson_ci(correct, n),
            "macro_precision": round(sum(macro_p) / max(1, len(macro_p)), 4),
            "macro_recall": round(sum(macro_r) / max(1, len(macro_r)), 4),
            "macro_f1": round(sum(macro_f1) / max(1, len(macro_f1)), 4),
            "uncertain_count": uncertain_count,
            "per_family": per_family_metrics,
            "secondary_role_family_predictions": secondary_hits,
            "misclassified": failures,
        }
    return out


def _eval_holdout_matching(
    bench_jobs: list[dict[str, Any]],
    queries: list[dict[str, Any]],
    holdout_by_id: dict[str, dict[str, Any]],
    semantic_matcher: SemanticMatcher,
) -> dict[str, Any]:
    pool_jobs = [holdout_by_id[ref["id"]] for ref in bench_jobs]

    jm1_profiles: dict[str, JobSkillProfile] = {}
    jm1_bm25_corpus: list[str] = []
    jm1_sem_inputs: list[tuple[str, str]] = []

    jm3_profiles: dict[str, tuple[Any, Any]] = {}
    jm3_bm25_corpus: list[str] = []
    jm3_sem_inputs: list[tuple[str, str]] = []

    for job in pool_jobs:
        jid = job["id"]
        cleaned = clean_job_text(job["description"])
        job["_cleaned"] = cleaned

        p1 = extract_job_skill_requirements([], cleaned)
        jm1_profiles[jid] = p1
        jm1_bm25_corpus.append(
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
        jm1_sem_inputs.append(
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
        occ3 = classify_job_occupation(
            job["title"],
            cleaned,
            [*p3.required_skills, *p3.preferred_skills, *p3.mentioned_skills],
        )
        jm3_profiles[jid] = (p3, occ3)
        jm3_bm25_corpus.append(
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
        jm3_sem_inputs.append(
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

    mode_defs = [
        ("jm1_skill_only", "jm1", ScoringWeights(skill=1.0, semantic=0.0, keyword=0.0), False),
        ("jm1_hybrid_degraded", "jm1", DEFAULT_SCORING_WEIGHTS, False),
        ("jm1_hybrid_full", "jm1", DEFAULT_SCORING_WEIGHTS, True),
        ("jm3_skill_only", "jm3", ScoringWeights(skill=1.0, semantic=0.0, keyword=0.0, occupation=0.0), False),
        ("jm3_hybrid_degraded", "jm3", JM3_SCORING_WEIGHTS, False),
        ("jm3_hybrid_full", "jm3", JM3_SCORING_WEIGHTS, True),
    ]

    mode_reports: dict[str, Any] = {}
    optics_id = "5e602852-3185-5416-871c-df560f46f122"

    for mode_name, engine, weights, use_sem in mode_defs:
        p3_vals: list[float] = []
        r3_vals: list[float] = []
        mrr_vals: list[float] = []
        ndcg3_vals: list[float] = []
        top1_vals: list[float] = []
        neg_total = 0
        neg_rejected = 0
        optics_top3_hits = 0

        by_family: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        by_seniority: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        query_details: list[dict[str, Any]] = []

        for q in queries:
            structured = {"technical_skills": q["skills"], "professional_summary": q["summary"]}
            if engine == "jm1":
                r_skills = extract_resume_skills(q["extracted_text"], structured)
                r_occ = None
                norm_fn = normalize_skill_list
                bm25_corpus = jm1_bm25_corpus
                sem_inputs = jm1_sem_inputs
            else:
                r_skills = extract_resume_skills_v2(q["extracted_text"], structured)
                r_occ = classify_resume_occupation(q["extracted_text"], structured, r_skills)
                norm_fn = normalize_skill_list_v2
                bm25_corpus = jm3_bm25_corpus
                sem_inputs = jm3_sem_inputs

            r_sem = build_resume_semantic_text(q["extracted_text"], structured, r_skills)
            r_bm25 = build_resume_bm25_query(q["extracted_text"], structured, r_skills)
            bm25_res = compute_bm25_scores(r_bm25, bm25_corpus)
            sem_res = (
                semantic_matcher.score_jobs(r_sem, sem_inputs, include_semantic=True)
                if use_sem
                else None
            )

            scored: list[tuple[float, float, float, str]] = []
            for idx, job in enumerate(pool_jobs):
                jid = job["id"]
                if engine == "jm1":
                    prof = jm1_profiles[jid]
                    occ_score, occ_note = None, None
                else:
                    prof, j_occ = jm3_profiles[jid]
                    occ_score, occ_note = compute_occupation_alignment(r_occ, j_occ)

                sk_res = compare_skills(
                    r_skills,
                    prof,
                    required_subweight=REQUIRED_SKILL_SUBWEIGHT,
                    preferred_subweight=PREFERRED_SKILL_SUBWEIGHT,
                    normalize_fn=norm_fn,
                )
                sem_sc = sem_res.scores.get(jid) if sem_res else None
                hyb = compute_hybrid_score(
                    skill_result=sk_res,
                    job_profile=prof,
                    semantic_score=sem_sc,
                    keyword_score=bm25_res.scores[idx],
                    has_resume_signal=True,
                    has_resume_skills=bool(r_skills),
                    has_job_signal=True,
                    job_experience_level=job.get("experience_level"),
                    degraded_mode=(not use_sem) or (sem_res is not None and not sem_res.available),
                    degraded_reason="Semantic disabled." if not use_sem else (sem_res.degraded_reason if sem_res else None),
                    weights=weights,
                    occupation_score=occ_score,
                    occupation_explanation=occ_note,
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

            p3_vals.append(p3)
            r3_vals.append(r3)
            mrr_vals.append(mrr_v)
            ndcg3_vals.append(ndcg3)
            top1_vals.append(top1)

            top3_set = set(ranked_ids[:3])
            for neg_id in q.get("difficult_negatives", []):
                neg_total += 1
                if neg_id not in top3_set:
                    neg_rejected += 1
            if optics_id in top3_set:
                optics_top3_hits += 1

            fam = q["target_role_family"]
            sen = q["seniority"]
            for bucket in (by_family[fam], by_seniority[sen]):
                bucket["p3"].append(p3)
                bucket["r3"].append(r3)
                bucket["mrr"].append(mrr_v)
                bucket["ndcg3"].append(ndcg3)
                bucket["top1"].append(top1)

            top1_job = holdout_by_id[ranked_ids[0]]
            query_details.append(
                {
                    "query_id": q["query_id"],
                    "target_role_family": fam,
                    "seniority": sen,
                    "top1_job_id": ranked_ids[0],
                    "top1_title": top1_job["title"],
                    "top1_rel": rel_map.get(ranked_ids[0], 0),
                    "top1_score": scored[0][0],
                    "top3_titles": [holdout_by_id[j]["title"] for j in ranked_ids[:3]],
                    "ndcg_at_3": round(ndcg3, 4),
                    "mrr": round(mrr_v, 4),
                    "p_at_3": round(p3, 4),
                    "r_at_3": round(r3, 4),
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
            sen: {
                "n_queries": len(vals["ndcg3"]),
                "mean_ndcg_at_3": round(sum(vals["ndcg3"]) / len(vals["ndcg3"]), 4),
                "mean_mrr": round(sum(vals["mrr"]) / len(vals["mrr"]), 4),
                "top1_hit_rate": round(sum(vals["top1"]) / len(vals["top1"]), 4),
                "ndcg_at_3_ci95": _bootstrap_ci(vals["ndcg3"]),
            }
            for sen, vals in sorted(by_seniority.items())
        }

        n_q = max(1, len(queries))
        mode_reports[mode_name] = {
            "n_queries": len(queries),
            "precision_at_3": round(sum(p3_vals) / n_q, 4),
            "recall_at_3": round(sum(r3_vals) / n_q, 4),
            "mrr": round(sum(mrr_vals) / n_q, 4),
            "ndcg_at_3": round(sum(ndcg3_vals) / n_q, 4),
            "top1_hit_rate": round(sum(top1_vals) / n_q, 4),
            "ndcg_at_3_ci95": _bootstrap_ci(ndcg3_vals),
            "mrr_ci95": _bootstrap_ci(mrr_vals),
            "difficult_negative_rejection_rate": round(neg_rejected / max(1, neg_total), 4),
            "difficult_negative_counts": f"{neg_rejected}/{neg_total}",
            "out_of_scope_top3_intrusions": optics_top3_hits,
            "by_family": fam_out,
            "by_seniority": sen_out,
            "queries": query_details,
        }

    return {"pool_jobs_count": len(pool_jobs), "modes": mode_reports}


def _eval_non_equivalence_traps(traps: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for engine, norm_fn, prof_cls in (
        ("jm1", normalize_skill_list, lambda req: JobSkillProfile(required_skills=[req], preferred_skills=[], required_skills_source="structured_field")),
        ("jm3", normalize_skill_list_v2, lambda req: JobSkillProfile(required_skills=[req], preferred_skills=[], required_skills_source="structured_field")),
    ):
        passed = 0
        violations: list[dict[str, Any]] = []
        for trap in traps:
            prof = prof_cls(trap["job_required"])
            comp = compare_skills([trap["resume_skill"]], prof, normalize_fn=norm_fn)
            if not comp.matched_required:
                passed += 1
            else:
                violations.append(trap)
        total = len(traps)
        out[engine] = {
            "passed": passed,
            "total": total,
            "pass_rate": round(passed / max(1, total), 4),
            "violations": violations,
        }
    return out


def run_audit() -> dict[str, Any]:
    t0 = time.perf_counter()
    holdout_payload = json.loads(HOLDOUT_DATASET_PATH.read_text(encoding="utf-8"))
    bench_payload = json.loads(AUDIT_BENCHMARK_PATH.read_text(encoding="utf-8"))

    anti_leak = holdout_payload["anti_leakage_audit"]
    assert anti_leak["passed"] is True, "External holdout anti-leakage check must pass!"
    assert anti_leak["company_overlaps_with_db"] == 0, "Zero DB company overlaps required!"

    holdout_by_id = {j["id"]: j for j in holdout_payload["jobs"]}
    bench_jobs = bench_payload["jobs"]
    queries = bench_payload["queries"]

    # Assert 24 distinct companies on the 24 audited external jobs
    audited_companies = [holdout_by_id[j["id"]]["company"] for j in bench_jobs]
    assert len(set(audited_companies)) == len(bench_jobs), "Each audited job must have a distinct company!"

    semantic_matcher = SemanticMatcher(
        model_name=DEFAULT_EMBEDDING_MODEL,
        enabled=True,
        local_files_only=False,
        max_cache_size=500,
    )
    holdout_skills = _eval_holdout_skills(bench_jobs, holdout_by_id)
    holdout_occ = _eval_holdout_occupation(bench_jobs, holdout_by_id)
    holdout_match = _eval_holdout_matching(bench_jobs, queries, holdout_by_id, semantic_matcher)
    trap_eval = _eval_non_equivalence_traps(bench_payload["non_equivalence_traps"])

    stage1_report = run_stage1_split_evaluation(["dev", "val", "test"])

    def _summarize_split(sp_dict: dict[str, Any], label_note: str) -> dict[str, Any]:
        sk3 = sp_dict["skill_extraction"]["jm3"]
        sk1 = sp_dict["skill_extraction"]["jm1"]
        occ3 = sp_dict["occupation_classification"]["jm3"]
        occ1 = sp_dict["occupation_classification"]["jm1"]
        m = sp_dict["matching"]["modes"]
        return {
            "status_note": label_note,
            "skill_n_jobs": sk3["n_jobs"],
            "jm1_skill_combined_f1": sk1["combined"]["f1"],
            "jm3_skill_combined_f1": sk3["combined"]["f1"],
            "jm3_skill_required_f1": sk3["required"]["f1"],
            "jm3_skill_preferred_f1": sk3["preferred"]["f1"],
            "jm1_occ_accuracy": occ1["accuracy"],
            "jm3_occ_accuracy": occ3["accuracy"],
            "jm3_occ_macro_f1": occ3["macro_f1"],
            "jm3_occ_uncertain": occ3["uncertain_count"],
            "matching_n_queries": m["jm3_hybrid_full"]["n_queries"],
            "jm1_hybrid_full_ndcg3": m["jm1_hybrid_full"]["ndcg_at_3"],
            "jm3_hybrid_degraded_ndcg3": m["jm3_hybrid_degraded"]["ndcg_at_3"],
            "jm3_hybrid_full_ndcg3": m["jm3_hybrid_full"]["ndcg_at_3"],
            "jm3_hybrid_full_mrr": m["jm3_hybrid_full"]["mrr"],
        }

    ext_summary = _summarize_split(
        {
            "skill_extraction": holdout_skills,
            "occupation_classification": holdout_occ,
            "matching": holdout_match,
        },
        "Fresh untouched external Arbeitnow holdout evaluated once on frozen v2.1-esco-onet",
    )

    comparison_table = {
        "dev": _summarize_split(
            stage1_report["splits"]["dev"],
            "Stage 1 dev split (PostgreSQL, used for rule/taxonomy refinement)",
        ),
        "val": _summarize_split(
            stage1_report["splits"]["val"],
            "Stage 1 val split (PostgreSQL, used for generalization sanity checks)",
        ),
        "consumed_test_v1": _summarize_split(
            stage1_report["splits"]["test"],
            "CONSUMED historical Stage 1 test split (not used for v2.1 tuning)",
        ),
        "external_holdout_arbeitnow_v2": ext_summary,
    }

    return {
        "audit_version": "jm3-stage2-validation-audit-v2",
        "taxonomy_version": JM3_SKILL_TAXONOMY_VERSION,
        "anti_leakage_audit": anti_leak,
        "benchmark_provenance": bench_payload["provenance"],
        "external_holdout_arbeitnow_v2": {
            "skill_extraction": holdout_skills,
            "occupation_classification": holdout_occ,
            "matching": holdout_match,
        },
        "non_equivalence_traps": trap_eval,
        "split_comparison_summary": comparison_table,
        "consumed_test_v1_per_family_occ": stage1_report["splits"]["test"]["occupation_classification"]["jm3"]["per_family"],
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run frozen JM-3 Stage 2 validation audit")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = run_audit()
    text_out = json.dumps(report, indent=2)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text_out, encoding="utf-8")
    print(text_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
