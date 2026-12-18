"""
Benchmark Evaluation Runner for CareerLens AI Job Matching Engine (JM-1).

Compares five evaluation modes across the exact same manually labelled dataset
without tuning weights on the test set:
1. skill_only
2. bm25_only
3. minilm_only
4. hybrid_degraded (Skill + BM25, dynamic re-normalization)
5. hybrid_full (Skill + BM25 + all-MiniLM-L6-v2)

Metrics reported (at K=3): Precision@3, Recall@3, MRR, NDCG@3.
"""

from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.matching.bm25_matcher import compute_bm25_scores  # noqa: E402
from app.services.matching.config import (  # noqa: E402
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_SCORING_WEIGHTS,
    PREFERRED_SKILL_SUBWEIGHT,
    REQUIRED_SKILL_SUBWEIGHT,
    ScoringWeights,
)
from app.services.matching.scoring import compute_hybrid_score  # noqa: E402
from app.services.matching.semantic_matcher import SemanticMatcher  # noqa: E402
from app.services.matching.skill_intelligence import (  # noqa: E402
    compare_skills,
    extract_job_skill_requirements,
    extract_resume_skills,
)
from app.services.matching.text_preprocessing import (  # noqa: E402
    build_job_bm25_text,
    build_job_semantic_text,
    build_resume_bm25_query,
    build_resume_semantic_text,
    clean_job_text,
)

DATASET_PATH = Path(__file__).resolve().parent / "matching_benchmark_dataset.json"


@dataclass(frozen=True)
class ModeMetrics:
    mode: str
    precision_at_3: float
    recall_at_3: float
    mrr: float
    ndcg_at_3: float
    top1_accuracy: float
    available: bool
    note: str | None = None


def _precision_at_k(ranked_ids: list[str], rel_map: dict[str, int], k: int = 3) -> float:
    top_k = ranked_ids[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for jid in top_k if rel_map.get(jid, 0) >= 2)
    return hits / len(top_k)


def _recall_at_k(ranked_ids: list[str], rel_map: dict[str, int], k: int = 3) -> float:
    relevant_total = sum(1 for rel in rel_map.values() if rel >= 2)
    if relevant_total == 0:
        return 0.0
    hits = sum(1 for jid in ranked_ids[:k] if rel_map.get(jid, 0) >= 2)
    return hits / relevant_total


def _mrr(ranked_ids: list[str], rel_map: dict[str, int]) -> float:
    for idx, jid in enumerate(ranked_ids, start=1):
        if rel_map.get(jid, 0) >= 2:
            return 1.0 / idx
    return 0.0


def _dcg(relevances: list[int]) -> float:
    total = 0.0
    for idx, rel in enumerate(relevances, start=1):
        total += ((2**rel) - 1) / math.log2(idx + 1)
    return total


def _ndcg_at_k(ranked_ids: list[str], rel_map: dict[str, int], k: int = 3) -> float:
    actual = [rel_map.get(jid, 0) for jid in ranked_ids[:k]]
    ideal = sorted(rel_map.values(), reverse=True)[:k]
    idcg = _dcg(ideal)
    if idcg <= 0.0:
        return 0.0
    return _dcg(actual) / idcg


def run_benchmark(
    dataset_path: Path = DATASET_PATH,
    *,
    local_files_only: bool = False,
) -> dict[str, Any]:
    """Run all 5 matching configurations against the benchmark dataset."""
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    jobs: list[dict[str, Any]] = payload["jobs"]
    queries: list[dict[str, Any]] = payload["queries"]

    job_profiles = []
    bm25_corpus: list[str] = []
    sem_inputs: list[tuple[str, str]] = []
    for job in jobs:
        cleaned = clean_job_text(job.get("description", ""))
        profile = extract_job_skill_requirements(job.get("required_skills"), cleaned)
        job_profiles.append(profile)
        bm25_corpus.append(
            build_job_bm25_text(
                title=job["title"],
                company=job["company"],
                location=job["location"],
                employment_type=job.get("employment_type"),
                experience_level=job.get("experience_level"),
                required_skills=profile.required_skills,
                preferred_skills=profile.preferred_skills,
                cleaned_description=cleaned,
            )
        )
        sem_inputs.append(
            (
                job["id"],
                build_job_semantic_text(
                    title=job["title"],
                    employment_type=job.get("employment_type"),
                    experience_level=job.get("experience_level"),
                    required_skills=profile.required_skills,
                    preferred_skills=profile.preferred_skills,
                    cleaned_description=cleaned,
                ),
            )
        )

    semantic_matcher = SemanticMatcher(
        model_name=DEFAULT_EMBEDDING_MODEL,
        enabled=True,
        local_files_only=local_files_only,
        max_cache_size=200,
    )

    mode_configs: list[tuple[str, ScoringWeights, bool]] = [
        ("skill_only", ScoringWeights(skill=1.0, semantic=0.0, keyword=0.0), False),
        ("bm25_only", ScoringWeights(skill=0.0, semantic=0.0, keyword=1.0), False),
        ("minilm_only", ScoringWeights(skill=0.0, semantic=1.0, keyword=0.0), True),
        ("hybrid_degraded", DEFAULT_SCORING_WEIGHTS, False),
        ("hybrid_full", DEFAULT_SCORING_WEIGHTS, True),
    ]

    metrics_by_mode: list[ModeMetrics] = []
    scenario_checks: list[dict[str, Any]] = []

    for mode_name, weights, use_semantic in mode_configs:
        p3_list: list[float] = []
        r3_list: list[float] = []
        mrr_list: list[float] = []
        ndcg3_list: list[float] = []
        top1_hits = 0
        mode_available = True
        mode_note: str | None = None

        for query in queries:
            resume_skills = extract_resume_skills(
                query["resume_text"], query.get("structured_analysis")
            )
            resume_sem = build_resume_semantic_text(
                query["resume_text"], query.get("structured_analysis"), resume_skills
            )
            resume_bm25 = build_resume_bm25_query(
                query["resume_text"], query.get("structured_analysis"), resume_skills
            )

            bm25_res = compute_bm25_scores(resume_bm25, bm25_corpus)
            if use_semantic:
                sem_res = semantic_matcher.score_jobs(resume_sem, sem_inputs)
                if not sem_res.available:
                    mode_available = False
                    mode_note = sem_res.degraded_reason
            else:
                sem_scores = {jid: None for jid, _ in sem_inputs}
                sem_res = None

            scored_jobs: list[tuple[float, float, float, str]] = []
            for idx, job in enumerate(jobs):
                profile = job_profiles[idx]
                skill_res = compare_skills(
                    resume_skills,
                    profile,
                    required_subweight=REQUIRED_SKILL_SUBWEIGHT,
                    preferred_subweight=PREFERRED_SKILL_SUBWEIGHT,
                )
                sem_score = (
                    sem_res.scores.get(job["id"]) if sem_res is not None else None
                )
                hybrid = compute_hybrid_score(
                    skill_result=skill_res,
                    job_profile=profile,
                    semantic_score=sem_score,
                    keyword_score=bm25_res.scores[idx],
                    has_resume_signal=True,
                    has_resume_skills=bool(resume_skills),
                    has_job_signal=True,
                    job_experience_level=job.get("experience_level"),
                    degraded_mode=(not use_semantic) or (sem_res is not None and not sem_res.available),
                    degraded_reason=sem_res.degraded_reason if sem_res else "Semantic disabled for mode.",
                    weights=weights,
                )
                overall = hybrid.overall_score if hybrid.overall_score is not None else -1.0
                sk_val = hybrid.skill_score if hybrid.skill_score is not None else -1.0
                kw_val = hybrid.keyword_score if hybrid.keyword_score is not None else -1.0
                scored_jobs.append((overall, sk_val, kw_val, job["id"]))

            scored_jobs.sort(key=lambda item: (-item[0], -item[1], -item[2], item[3]))
            ranked_ids = [item[3] for item in scored_jobs]

            rel_map: dict[str, int] = query["relevance"]
            p3_list.append(_precision_at_k(ranked_ids, rel_map, k=3))
            r3_list.append(_recall_at_k(ranked_ids, rel_map, k=3))
            mrr_list.append(_mrr(ranked_ids, rel_map))
            ndcg3_list.append(_ndcg_at_k(ranked_ids, rel_map, k=3))
            if rel_map.get(ranked_ids[0], 0) >= 2:
                top1_hits += 1

            if mode_name in {"hybrid_full", "hybrid_degraded"}:
                scenario_checks.append(
                    {
                        "mode": mode_name,
                        "query_id": query["id"],
                        "scenario": query["scenario"],
                        "top_3": ranked_ids[:3],
                        "top_1_score": scored_jobs[0][0],
                        "top_1_relevance": rel_map.get(ranked_ids[0], 0),
                    }
                )

        n = max(1, len(queries))
        metrics_by_mode.append(
            ModeMetrics(
                mode=mode_name,
                precision_at_3=round(sum(p3_list) / n, 4),
                recall_at_3=round(sum(r3_list) / n, 4),
                mrr=round(sum(mrr_list) / n, 4),
                ndcg_at_3=round(sum(ndcg3_list) / n, 4),
                top1_accuracy=round(top1_hits / n, 4),
                available=mode_available,
                note=mode_note,
            )
        )

    return {
        "dataset": payload["metadata"]["name"],
        "num_jobs": len(jobs),
        "num_queries": len(queries),
        "metrics": metrics_by_mode,
        "scenario_checks": scenario_checks,
        "semantic_health": semantic_matcher.get_health_snapshot(),
    }


def _print_report(report: dict[str, Any]) -> None:
    print(
        f"Benchmark: {report['dataset']} | Jobs={report['num_jobs']} | Queries={report['num_queries']}"
    )
    print(
        f"{'Mode':<18} {'Avail':<6} {'P@3':>8} {'R@3':>8} {'MRR':>8} {'NDCG@3':>8} {'Top1@Rel>=2':>12}"
    )
    print("-" * 74)
    for m in report["metrics"]:
        print(
            f"{m.mode:<18} {str(m.available):<6} {m.precision_at_3:>8.4f} "
            f"{m.recall_at_3:>8.4f} {m.mrr:>8.4f} {m.ndcg_at_3:>8.4f} {m.top1_accuracy:>12.4f}"
        )
        if m.note:
            print(f"  note: {m.note}")
    print("\nHybrid Scenario Checks (top_3):")
    for sc in report["scenario_checks"]:
        print(
            f"  [{sc['mode']}] {sc['scenario']} ({sc['query_id']}): "
            f"top1_score={sc['top_1_score']} rel={sc['top_1_relevance']} top3={sc['top_3']}"
        )


if __name__ == "__main__":
    result = run_benchmark()
    _print_report(result)
