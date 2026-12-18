"""
Rigorous Non-Leakage Evaluation Harness for JM-3 Stage 2 (ESCO/O*NET Skill & Occupation Intelligence).

Compares JM-1 baseline vs JM-3 Stage 2 strictly inside split boundaries loaded from
`tests/backend/jm3_stage2_splits.json`:
1. Skill extraction precision / recall / F1 (required, preferred, combined) + FP/FN audit.
2. Occupation classification accuracy / macro-P, R, F1 / abstentions + error audit.
3. Job-to-resume matching ranking metrics: NDCG@3, Precision@3, Recall@3, MRR, Top-1
   across skill_only, hybrid_degraded, and hybrid_full modes (with MiniLM frozen).
4. Stratified breakdowns (provider, country, role family, experience level),
   bootstrap uncertainty notes, dev/val/test generalization gaps, and latency/memory stats.
"""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import statistics
import sys
import time
import tracemalloc
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.services.job_ingestion_service import classify_tech_category  # noqa: E402
from app.services.matching.bm25_matcher import compute_bm25_scores  # noqa: E402
from app.services.matching.config import (  # noqa: E402
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_SCORING_WEIGHTS,
    JM3_SCORING_WEIGHTS,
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
    compare_skills,
    extract_job_skill_requirements,
    extract_resume_skills,
    normalize_skill_list,
)
from app.services.matching.taxonomy_v2 import (  # noqa: E402
    extract_job_skill_requirements_v2,
    extract_resume_skills_v2,
    load_taxonomy_v2_data,
    normalize_skill_list_v2,
)
from app.services.matching.text_preprocessing import (  # noqa: E402
    build_job_bm25_text,
    build_job_semantic_text,
    build_resume_bm25_query,
    build_resume_semantic_text,
    clean_job_text,
)

SPLITS_PATH = REPO_ROOT / "tests" / "backend" / "jm3_stage2_splits.json"
BENCHMARK_PATH = REPO_ROOT / "tests" / "backend" / "jm3_stage2_eval_benchmark.json"


def _load_split_jobs(job_ids: list[str]) -> dict[str, dict[str, Any]]:
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    with SessionLocal() as db:
        rows = db.execute(
            text(
                """
                SELECT id::text, source_name, title, company, location,
                       employment_type, experience_level, required_skills,
                       description, job_metadata
                FROM jobs
                WHERE id::text = ANY(:ids)
                ORDER BY id::text
                """
            ),
            {"ids": job_ids},
        ).all()

    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        meta = r[9] if isinstance(r[9], dict) else {}
        prov = meta.get("provenance") if isinstance(meta.get("provenance"), dict) else {}
        out[r[0]] = {
            "id": r[0],
            "source_name": r[1] or "unknown",
            "title": r[2],
            "company": r[3],
            "location": r[4],
            "employment_type": r[5],
            "experience_level": r[6] or "Unspecified",
            "required_skills": r[7] or [],
            "description": r[8] or "",
            "job_metadata": meta,
            "country": prov.get("country") or "Unspecified",
            "cleaned_description": clean_job_text(r[8] or ""),
        }
    return out


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    prec = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    rec = tp / (tp + fn) if (tp + fn) > 0 else (1.0 if fp == 0 else 0.0)
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
    }


def _evaluate_skill_extraction(
    ref_items: list[dict[str, Any]],
    jobs_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    for engine in ("jm1", "jm3"):
        req_tp = req_fp = req_fn = 0
        pref_tp = pref_fp = pref_fn = 0
        comb_tp = comb_fp = comb_fn = 0
        macro_f1s: list[float] = []
        failures: list[dict[str, Any]] = []

        for item in ref_items:
            job = jobs_by_id[item["job_id"]]
            gold_req = {s.lower() for s in item["gold_required_skills"]}
            gold_pref = {s.lower() for s in item["gold_preferred_skills"]}
            gold_comb = gold_req | gold_pref

            if engine == "jm1":
                prof = extract_job_skill_requirements(
                    job["required_skills"], job["cleaned_description"]
                )
            else:
                prof = extract_job_skill_requirements_v2(
                    job["required_skills"], job["cleaned_description"]
                )

            pred_req = {s.lower() for s in prof.required_skills}
            pred_pref = {s.lower() for s in prof.preferred_skills}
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

            if gold_comb or pred_comb:
                item_f1 = _prf(c_tp, c_fp, c_fn)["f1"]
            else:
                item_f1 = 1.0
            macro_f1s.append(item_f1)

            if r_fp or r_fn or p_fp or p_fn:
                failures.append(
                    {
                        "job_id": item["job_id"],
                        "title": job["title"],
                        "source": job["source_name"],
                        "req_fp": sorted(pred_req - gold_req),
                        "req_fn": sorted(gold_req - pred_req),
                        "pref_fp": sorted(pred_pref - gold_pref),
                        "pref_fn": sorted(gold_pref - pred_pref),
                    }
                )

        results[engine] = {
            "n_jobs": len(ref_items),
            "required": _prf(req_tp, req_fp, req_fn),
            "preferred": _prf(pref_tp, pref_fp, pref_fn),
            "combined": _prf(comb_tp, comb_fp, comb_fn),
            "macro_combined_f1": round(
                sum(macro_f1s) / max(1, len(macro_f1s)), 4
            ),
            "failure_cases": failures[:6],
        }
    return results


def _evaluate_occupation_classification(
    ref_items: list[dict[str, Any]],
    jobs_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    labels = sorted({item["gold_role_family"] for item in ref_items})

    for engine in ("jm1", "jm3"):
        correct = 0
        uncertain_count = 0
        per_class = {lbl: {"tp": 0, "fp": 0, "fn": 0} for lbl in labels}
        failures: list[dict[str, Any]] = []

        for item in ref_items:
            job = jobs_by_id[item["job_id"]]
            gold = item["gold_role_family"]
            meta = job["job_metadata"]
            src = job["source_name"]
            if src == "jobicy":
                raw_cats = [str(x) for x in (meta.get("industries") or []) if str(x).strip()]
            elif src == "himalayas":
                raw_cats = [
                    str(x)
                    for x in [
                        *(meta.get("parent_categories") or []),
                        *(meta.get("categories") or []),
                    ]
                    if str(x).strip()
                ]
            else:
                raw_cats = [str(meta.get("category"))] if meta.get("category") else []

            if engine == "jm1":
                pred = classify_tech_category(
                    job["title"], categories=raw_cats, description=job["description"]
                )
            else:
                prof = extract_job_skill_requirements_v2(
                    job["required_skills"], job["cleaned_description"]
                )
                occ = classify_job_occupation(
                    job["title"],
                    job["cleaned_description"],
                    [
                        *prof.required_skills,
                        *prof.preferred_skills,
                        *prof.mentioned_skills,
                    ],
                )
                pred = occ.role_family
                if occ.is_uncertain:
                    uncertain_count += 1

            if pred == gold:
                correct += 1
                per_class[gold]["tp"] += 1
            else:
                per_class[gold]["fn"] += 1
                if pred in per_class:
                    per_class[pred]["fp"] += 1
                failures.append(
                    {
                        "job_id": item["job_id"],
                        "title": job["title"],
                        "gold": gold,
                        "pred": pred,
                    }
                )

        macro_p: list[float] = []
        macro_r: list[float] = []
        macro_f1: list[float] = []
        per_family_metrics: dict[str, Any] = {}
        for lbl, counts in per_class.items():
            m = _prf(counts["tp"], counts["fp"], counts["fn"])
            per_family_metrics[lbl] = m
            macro_p.append(m["precision"])
            macro_r.append(m["recall"])
            macro_f1.append(m["f1"])

        n = max(1, len(ref_items))
        results[engine] = {
            "n_jobs": len(ref_items),
            "accuracy": round(correct / n, 4),
            "macro_precision": round(sum(macro_p) / max(1, len(macro_p)), 4),
            "macro_recall": round(sum(macro_r) / max(1, len(macro_r)), 4),
            "macro_f1": round(sum(macro_f1) / max(1, len(macro_f1)), 4),
            "uncertain_count": uncertain_count,
            "per_family": per_family_metrics,
            "misclassified": failures[:6],
        }
    return results


def _precision_at_k(ranked: list[str], rel: dict[str, int], k: int = 3) -> float:
    top = ranked[:k]
    return sum(1 for jid in top if rel.get(jid, 0) >= 2) / len(top) if top else 0.0


def _recall_at_k(ranked: list[str], rel: dict[str, int], k: int = 3) -> float:
    tot = sum(1 for v in rel.values() if v >= 2)
    return (
        sum(1 for jid in ranked[:k] if rel.get(jid, 0) >= 2) / tot
        if tot > 0
        else 0.0
    )


def _mrr(ranked: list[str], rel: dict[str, int]) -> float:
    for idx, jid in enumerate(ranked, start=1):
        if rel.get(jid, 0) >= 2:
            return 1.0 / idx
    return 0.0


def _dcg(rels: list[int]) -> float:
    return sum(((2**r) - 1) / math.log2(idx + 1) for idx, r in enumerate(rels, start=1))


def _ndcg_at_k(ranked: list[str], rel: dict[str, int], k: int = 3) -> float:
    actual = [rel.get(jid, 0) for jid in ranked[:k]]
    ideal = sorted(rel.values(), reverse=True)[:k]
    idcg = _dcg(ideal)
    return _dcg(actual) / idcg if idcg > 0 else 0.0


def _bootstrap_ci(values: list[float], n_boot: int = 500, seed: int = 42) -> list[float]:
    if len(values) < 2:
        val = round(values[0], 4) if values else 0.0
        return [val, val]
    rng = random.Random(seed)
    means: list[float] = []
    n = len(values)
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo = means[int(0.025 * (n_boot - 1))]
    hi = means[int(0.975 * (n_boot - 1))]
    return [round(lo, 4), round(hi, 4)]


def _evaluate_matching_split(
    split_name: str,
    split_job_ids: list[str],
    queries: list[dict[str, Any]],
    jobs_by_id: dict[str, dict[str, Any]],
    semantic_matcher: SemanticMatcher,
) -> dict[str, Any]:
    """Evaluate matching modes strictly within a single split's job pool."""
    pool_jobs = [jobs_by_id[jid] for jid in split_job_ids if jid in jobs_by_id]

    # Prebuild JM-1 and JM-3 artifacts for all jobs in this split
    prep_t0 = time.perf_counter()
    jm1_artifacts: dict[str, Any] = {}
    jm1_bm25_corpus: list[str] = []
    jm1_sem_inputs: list[tuple[str, str]] = []
    for job in pool_jobs:
        prof = extract_job_skill_requirements(
            job["required_skills"], job["cleaned_description"]
        )
        jm1_artifacts[job["id"]] = prof
        jm1_bm25_corpus.append(
            build_job_bm25_text(
                title=job["title"],
                company=job["company"],
                location=job["location"],
                employment_type=job["employment_type"],
                experience_level=job["experience_level"],
                required_skills=prof.required_skills,
                preferred_skills=prof.preferred_skills,
                cleaned_description=job["cleaned_description"],
            )
        )
        jm1_sem_inputs.append(
            (
                job["id"],
                build_job_semantic_text(
                    title=job["title"],
                    employment_type=job["employment_type"],
                    experience_level=job["experience_level"],
                    required_skills=prof.required_skills,
                    preferred_skills=prof.preferred_skills,
                    cleaned_description=job["cleaned_description"],
                ),
            )
        )
    jm1_prep_ms = (time.perf_counter() - prep_t0) * 1000.0

    prep3_t0 = time.perf_counter()
    jm3_artifacts: dict[str, tuple[Any, Any]] = {}
    jm3_bm25_corpus: list[str] = []
    jm3_sem_inputs: list[tuple[str, str]] = []
    for job in pool_jobs:
        prof3 = extract_job_skill_requirements_v2(
            job["required_skills"], job["cleaned_description"]
        )
        occ3 = classify_job_occupation(
            job["title"],
            job["cleaned_description"],
            [
                *prof3.required_skills,
                *prof3.preferred_skills,
                *prof3.mentioned_skills,
            ],
        )
        jm3_artifacts[job["id"]] = (prof3, occ3)
        jm3_bm25_corpus.append(
            build_job_bm25_text(
                title=job["title"],
                company=job["company"],
                location=job["location"],
                employment_type=job["employment_type"],
                experience_level=job["experience_level"],
                required_skills=prof3.required_skills,
                preferred_skills=prof3.preferred_skills,
                cleaned_description=job["cleaned_description"],
            )
        )
        jm3_sem_inputs.append(
            (
                job["id"],
                build_job_semantic_text(
                    title=job["title"],
                    employment_type=job["employment_type"],
                    experience_level=job["experience_level"],
                    required_skills=prof3.required_skills,
                    preferred_skills=prof3.preferred_skills,
                    cleaned_description=job["cleaned_description"],
                ),
            )
        )
    jm3_prep_ms = (time.perf_counter() - prep3_t0) * 1000.0

    mode_defs = [
        ("jm1_skill_only", "jm1", ScoringWeights(skill=1.0, semantic=0.0, keyword=0.0), False),
        ("jm1_hybrid_degraded", "jm1", DEFAULT_SCORING_WEIGHTS, False),
        ("jm1_hybrid_full", "jm1", DEFAULT_SCORING_WEIGHTS, True),
        ("jm3_skill_only", "jm3", ScoringWeights(skill=1.0, semantic=0.0, keyword=0.0, occupation=0.0), False),
        ("jm3_hybrid_degraded", "jm3", JM3_SCORING_WEIGHTS, False),
        ("jm3_hybrid_full", "jm3", JM3_SCORING_WEIGHTS, True),
    ]

    mode_reports: dict[str, Any] = {}
    slice_logs: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for mode_name, engine, weights, use_sem in mode_defs:
        p3_vals: list[float] = []
        r3_vals: list[float] = []
        mrr_vals: list[float] = []
        ndcg3_vals: list[float] = []
        top1_vals: list[float] = []
        query_latencies_ms: list[float] = []
        query_details: list[dict[str, Any]] = []

        for q in queries:
            q_t0 = time.perf_counter()
            if engine == "jm1":
                r_skills = extract_resume_skills(
                    q["resume_text"], q.get("structured_analysis")
                )
                r_occ = None
                norm_fn = normalize_skill_list
                bm25_corpus = jm1_bm25_corpus
                sem_inputs = jm1_sem_inputs
            else:
                r_skills = extract_resume_skills_v2(
                    q["resume_text"], q.get("structured_analysis")
                )
                r_occ = classify_resume_occupation(
                    q["resume_text"], q.get("structured_analysis"), r_skills
                )
                norm_fn = normalize_skill_list_v2
                bm25_corpus = jm3_bm25_corpus
                sem_inputs = jm3_sem_inputs

            r_sem = build_resume_semantic_text(
                q["resume_text"], q.get("structured_analysis"), r_skills
            )
            r_bm25 = build_resume_bm25_query(
                q["resume_text"], q.get("structured_analysis"), r_skills
            )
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
                    prof = jm1_artifacts[jid]
                    occ_score = None
                    occ_note = None
                else:
                    prof, j_occ = jm3_artifacts[jid]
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
                    job_experience_level=job["experience_level"],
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
            rel_map: dict[str, int] = q["relevance"]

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
            query_latencies_ms.append((time.perf_counter() - q_t0) * 1000.0)

            top1_job = jobs_by_id[ranked_ids[0]]
            q_rec = {
                "query_id": q["id"],
                "target_role_family": q["target_role_family"],
                "top1_job_id": ranked_ids[0],
                "top1_title": top1_job["title"],
                "top1_source": top1_job["source_name"],
                "top1_country": top1_job["country"],
                "top1_exp": top1_job["experience_level"],
                "top1_rel": rel_map.get(ranked_ids[0], 0),
                "top1_score": scored[0][0],
                "ndcg_at_3": round(ndcg3, 4),
                "mrr": round(mrr_v, 4),
                "p_at_3": round(p3, 4),
            }
            query_details.append(q_rec)

            if mode_name in {"jm1_hybrid_full", "jm3_hybrid_full"}:
                # Bucket by primary relevant job metadata for stratified analysis
                primary_rel_ids = [k for k, v in rel_map.items() if v >= 3] or [
                    k for k, v in rel_map.items() if v >= 2
                ]
                if primary_rel_ids:
                    pj = jobs_by_id[primary_rel_ids[0]]
                    slice_logs[mode_name].append(
                        {
                            "provider": pj["source_name"],
                            "country": (
                                "India"
                                if pj["country"] in {"India", "APAC (incl. India-eligible)"}
                                else "Global"
                            ),
                            "role_family": q["target_role_family"],
                            "experience_level": pj["experience_level"],
                            "ndcg_at_3": ndcg3,
                            "top1": top1,
                        }
                    )

        n = max(1, len(queries))
        mode_reports[mode_name] = {
            "n_queries": len(queries),
            "precision_at_3": round(sum(p3_vals) / n, 4),
            "recall_at_3": round(sum(r3_vals) / n, 4),
            "mrr": round(sum(mrr_vals) / n, 4),
            "ndcg_at_3": round(sum(ndcg3_vals) / n, 4),
            "top1_accuracy": round(sum(top1_vals) / n, 4),
            "ndcg_at_3_ci95": _bootstrap_ci(ndcg3_vals),
            "mrr_ci95": _bootstrap_ci(mrr_vals),
            "avg_query_latency_ms": round(statistics.mean(query_latencies_ms), 2)
            if query_latencies_ms
            else 0.0,
            "query_details": query_details,
        }

    # Stratified slice summaries for jm1_hybrid_full vs jm3_hybrid_full
    slices_summary: dict[str, Any] = {}
    for m_name, rows in slice_logs.items():
        by_dim: dict[str, dict[str, list[float]]] = {
            "provider": defaultdict(list),
            "country": defaultdict(list),
            "role_family": defaultdict(list),
            "experience_level": defaultdict(list),
        }
        for row in rows:
            for dim in by_dim:
                by_dim[dim][row[dim]].append(row["ndcg_at_3"])
        slices_summary[m_name] = {
            dim: {
                key: {
                    "n": len(vals),
                    "mean_ndcg_at_3": round(sum(vals) / len(vals), 4),
                }
                for key, vals in sorted(groups.items())
            }
            for dim, groups in by_dim.items()
        }

    return {
        "split": split_name,
        "pool_jobs_count": len(pool_jobs),
        "jm1_prep_ms_total": round(jm1_prep_ms, 2),
        "jm3_prep_ms_total": round(jm3_prep_ms, 2),
        "jm3_prep_ms_per_job": round(jm3_prep_ms / max(1, len(pool_jobs)), 3),
        "modes": mode_reports,
        "stratified_slices": slices_summary,
    }


def run_evaluation(requested_splits: list[str]) -> dict[str, Any]:
    tracemalloc.start()
    tax_t0 = time.perf_counter()
    load_taxonomy_v2_data()
    tax_load_ms = (time.perf_counter() - tax_t0) * 1000.0

    splits_payload = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    bench_payload = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))

    all_ids: list[str] = []
    for sp in requested_splits:
        all_ids.extend(splits_payload["splits"][sp]["job_ids"])
    jobs_by_id = _load_split_jobs(all_ids)

    semantic_matcher = SemanticMatcher(
        model_name=DEFAULT_EMBEDDING_MODEL,
        enabled=True,
        local_files_only=False,
        max_cache_size=500,
    )

    ref_by_split: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in bench_payload["reference_jobs"]:
        if item["split"] in requested_splits:
            ref_by_split[item["split"]].append(item)

    queries_by_split: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for q in bench_payload["matching_queries"]:
        if q["split"] in requested_splits:
            queries_by_split[q["split"]].append(q)

    split_reports: dict[str, Any] = {}
    for sp in requested_splits:
        ref_items = ref_by_split.get(sp, [])
        q_items = queries_by_split.get(sp, [])
        split_reports[sp] = {
            "skill_extraction": _evaluate_skill_extraction(ref_items, jobs_by_id)
            if ref_items
            else None,
            "occupation_classification": _evaluate_occupation_classification(
                ref_items, jobs_by_id
            )
            if ref_items
            else None,
            "matching": _evaluate_matching_split(
                sp,
                splits_payload["splits"][sp]["job_ids"],
                q_items,
                jobs_by_id,
                semantic_matcher,
            )
            if q_items
            else None,
        }

    current_mem, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # Compute generalization gaps between splits when available
    gaps: dict[str, Any] = {}
    if "dev" in split_reports and "val" in split_reports:
        gaps["dev_minus_val"] = _compute_gap(split_reports["dev"], split_reports["val"])
    if "val" in split_reports and "test" in split_reports:
        gaps["val_minus_test"] = _compute_gap(split_reports["val"], split_reports["test"])

    return {
        "anti_leakage_audit": splits_payload["metadata"]["anti_leakage_audit"],
        "benchmark_provenance": bench_payload["metadata"]["ground_truth_provenance"],
        "splits_evaluated": requested_splits,
        "performance": {
            "taxonomy_load_ms": round(tax_load_ms, 2),
            "peak_traced_memory_mb": round(peak_mem / (1024 * 1024), 2),
            "current_traced_memory_mb": round(current_mem / (1024 * 1024), 2),
        },
        "splits": split_reports,
        "generalization_gaps": gaps,
    }


def _compute_gap(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if a.get("skill_extraction") and b.get("skill_extraction"):
        out["jm3_skill_combined_f1_delta"] = round(
            a["skill_extraction"]["jm3"]["combined"]["f1"]
            - b["skill_extraction"]["jm3"]["combined"]["f1"],
            4,
        )
    if a.get("occupation_classification") and b.get("occupation_classification"):
        out["jm3_occ_accuracy_delta"] = round(
            a["occupation_classification"]["jm3"]["accuracy"]
            - b["occupation_classification"]["jm3"]["accuracy"],
            4,
        )
    if a.get("matching") and b.get("matching"):
        out["jm3_hybrid_full_ndcg3_delta"] = round(
            a["matching"]["modes"]["jm3_hybrid_full"]["ndcg_at_3"]
            - b["matching"]["modes"]["jm3_hybrid_full"]["ndcg_at_3"],
            4,
        )
        out["jm3_hybrid_full_mrr_delta"] = round(
            a["matching"]["modes"]["jm3_hybrid_full"]["mrr"]
            - b["matching"]["modes"]["jm3_hybrid_full"]["mrr"],
            4,
        )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate JM-3 Stage 2 across splits.")
    parser.add_argument(
        "--splits",
        default="dev,val",
        help="Comma-separated splits to evaluate (e.g., dev,val or dev,val,test).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to save full JSON evaluation output.",
    )
    args = parser.parse_args()
    requested = [s.strip() for s in args.splits.split(",") if s.strip()]
    report = run_evaluation(requested)
    text_out = json.dumps(report, indent=2)
    if args.output is not None:
        args.output.write_text(text_out, encoding="utf-8")
    print(text_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
