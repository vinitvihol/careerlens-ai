"""
Build deterministic, company-grouped, near-duplicate-free dev/val/test splits
over the 365 retained JM-3 Stage 1 jobs stored in PostgreSQL.

Anti-leakage guarantees:
1. All jobs sharing a normalized company name are placed in the same split.
2. Any two jobs whose cleaned descriptions have 5-shingle Jaccard >= 0.45
   are linked into the same connected component prior to splitting.
3. Whole components are stratified greedily across dev (50%), val (20%),
   and test (30%) using deterministic ordering.
"""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import re
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.services.matching.text_preprocessing import clean_job_text  # noqa: E402

OUTPUT_PATH = REPO_ROOT / "tests" / "backend" / "jm3_stage2_splits.json"
SPLIT_TARGETS = {"dev": 0.50, "val": 0.20, "test": 0.30}
JACCARD_THRESHOLD = 0.45
RANDOM_SEED = 42


def _norm_company(name: str | None) -> str:
    cleaned = re.sub(r"\s+", " ", (name or "").strip().lower())
    return cleaned


def _make_shingles(description: str, k: int = 5) -> set[tuple[str, ...]]:
    tokens = re.sub(r"\W+", " ", clean_job_text(description).lower()).split()
    if len(tokens) < k:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def _jaccard(a: set[tuple[str, ...]], b: set[tuple[str, ...]]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / len(a | b)


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def build_splits() -> dict[str, Any]:
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    with SessionLocal() as db:
        rows = db.execute(
            text(
                """
                SELECT id::text,
                       source_name,
                       title,
                       company,
                       COALESCE(experience_level, 'Unspecified') AS exp_level,
                       COALESCE(job_metadata->'provenance'->>'country', 'Unspecified') AS country,
                       COALESCE(job_metadata->'provenance'->>'job_category', 'Other') AS category,
                       description
                FROM jobs
                WHERE job_metadata->'provenance'->>'processing_version' = 'jm3-stage1-v1'
                ORDER BY id::text
                """
            )
        ).all()

    jobs = [
        {
            "id": r[0],
            "source_name": r[1] or "unknown",
            "title": r[2],
            "company": r[3],
            "norm_company": _norm_company(r[3]),
            "exp_level": r[4],
            "country": r[5],
            "category": r[6],
            "shingles": _make_shingles(r[7] or ""),
        }
        for r in rows
    ]

    n = len(jobs)
    uf = _UnionFind(n)

    # 1. Link identical normalized companies
    by_company: dict[str, list[int]] = defaultdict(list)
    for idx, job in enumerate(jobs):
        if job["norm_company"]:
            by_company[job["norm_company"]].append(idx)
    for idxs in by_company.values():
        for j in idxs[1:]:
            uf.union(idxs[0], j)

    # 2. Link cross-company or within-company near-duplicates (Jaccard >= threshold)
    linked_near_dups = 0
    for i in range(n):
        sh_i = jobs[i]["shingles"]
        if not sh_i:
            continue
        for j in range(i + 1, n):
            sh_j = jobs[j]["shingles"]
            if not sh_j:
                continue
            # Quick size-bound prune: |A∩B|/|A∪B| <= min(|A|,|B|)/max(|A|,|B|)
            len_i, len_j = len(sh_i), len(sh_j)
            if min(len_i, len_j) / max(len_i, len_j) < JACCARD_THRESHOLD:
                continue
            if _jaccard(sh_i, sh_j) >= JACCARD_THRESHOLD:
                if uf.find(i) != uf.find(j):
                    linked_near_dups += 1
                uf.union(i, j)

    comp_map: dict[int, list[int]] = defaultdict(list)
    for idx in range(n):
        comp_map[uf.find(idx)].append(idx)
    components = list(comp_map.values())

    # Deterministic sort: largest groups first (for tight balance), deterministic RNG tie-break
    rng = random.Random(RANDOM_SEED)
    tie_breakers = {
        min(jobs[i]["id"] for i in comp): rng.random() for comp in components
    }
    components.sort(
        key=lambda comp: (-len(comp), tie_breakers[min(jobs[i]["id"] for i in comp)])
    )

    total_src = Counter(j["source_name"] for j in jobs)
    total_country = Counter(
        "India" if j["country"] in {"India", "APAC (incl. India-eligible)"} else "Global"
        for j in jobs
    )
    total_cat = Counter(j["category"] for j in jobs)

    split_names = ("dev", "val", "test")
    split_counts = {s: 0 for s in split_names}
    split_src: dict[str, Counter[str]] = {s: Counter() for s in split_names}
    split_country: dict[str, Counter[str]] = {s: Counter() for s in split_names}
    split_cat: dict[str, Counter[str]] = {s: Counter() for s in split_names}
    split_jobs: dict[str, list[dict[str, Any]]] = {s: [] for s in split_names}
    split_of_idx: dict[int, str] = {}

    for comp in components:
        comp_size = len(comp)
        comp_src = Counter(jobs[i]["source_name"] for i in comp)
        comp_cntry = Counter(
            "India"
            if jobs[i]["country"] in {"India", "APAC (incl. India-eligible)"}
            else "Global"
            for i in comp
        )
        comp_cat = Counter(jobs[i]["category"] for i in comp)

        best_split = "dev"
        best_delta = float("inf")
        for s in split_names:
            target_ratio = SPLIT_TARGETS[s]
            target_size = target_ratio * n
            before_sz = split_counts[s]
            after_sz = before_sz + comp_size
            delta = (
                ((after_sz - target_size) ** 2 - (before_sz - target_size) ** 2)
                / max(1.0, target_size)
            ) * 3.0

            # Stratify sources, India vs Global, and domains using global MSE delta
            for src_key, src_tot in total_src.items():
                before_v = split_src[s][src_key]
                after_v = before_v + comp_src[src_key]
                exp_val = target_ratio * src_tot
                delta += (
                    ((after_v - exp_val) ** 2 - (before_v - exp_val) ** 2)
                    / max(1.0, exp_val)
                )
            for cnt_key, cnt_tot in total_country.items():
                before_v = split_country[s][cnt_key]
                after_v = before_v + comp_cntry[cnt_key]
                exp_val = target_ratio * cnt_tot
                delta += (
                    ((after_v - exp_val) ** 2 - (before_v - exp_val) ** 2)
                    / max(1.0, exp_val)
                )
            for cat_key, cat_tot in total_cat.items():
                before_v = split_cat[s][cat_key]
                after_v = before_v + comp_cat[cat_key]
                exp_val = target_ratio * cat_tot
                delta += (
                    ((after_v - exp_val) ** 2 - (before_v - exp_val) ** 2)
                    / max(1.0, exp_val)
                )

            if delta < best_delta:
                best_delta = delta
                best_split = s

        split_counts[best_split] += comp_size
        split_src[best_split].update(comp_src)
        split_country[best_split].update(comp_cntry)
        split_cat[best_split].update(comp_cat)
        for idx in comp:
            split_of_idx[idx] = best_split
            split_jobs[best_split].append(jobs[idx])

    # Programmatic anti-leakage verification
    companies_by_split = {
        s: {j["norm_company"] for j in split_jobs[s] if j["norm_company"]}
        for s in split_names
    }
    company_overlaps = {
        "dev_val": len(companies_by_split["dev"] & companies_by_split["val"]),
        "dev_test": len(companies_by_split["dev"] & companies_by_split["test"]),
        "val_test": len(companies_by_split["val"] & companies_by_split["test"]),
    }

    cross_split_near_dups = 0
    for i in range(n):
        sh_i = jobs[i]["shingles"]
        if not sh_i:
            continue
        for j in range(i + 1, n):
            if split_of_idx[i] == split_of_idx[j]:
                continue
            sh_j = jobs[j]["shingles"]
            if not sh_j:
                continue
            if min(len(sh_i), len(sh_j)) / max(len(sh_i), len(sh_j)) < JACCARD_THRESHOLD:
                continue
            if _jaccard(sh_i, sh_j) >= JACCARD_THRESHOLD:
                cross_split_near_dups += 1

    assert all(v == 0 for v in company_overlaps.values()), f"Company leakage: {company_overlaps}"
    assert cross_split_near_dups == 0, f"Near-dup leakage: {cross_split_near_dups}"

    splits_out: dict[str, Any] = {}
    for s in split_names:
        items = sorted(split_jobs[s], key=lambda x: x["id"])
        splits_out[s] = {
            "count": len(items),
            "unique_companies": len(companies_by_split[s]),
            "by_source": dict(Counter(x["source_name"] for x in items)),
            "by_country": dict(Counter(x["country"] for x in items)),
            "by_stage1_category": dict(Counter(x["category"] for x in items)),
            "by_experience_level": dict(Counter(x["exp_level"] for x in items)),
            "job_ids": [x["id"] for x in items],
        }

    artifact = {
        "metadata": {
            "version": "jm3-stage2-splits-v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "processing_version": "jm3-stage1-v1",
            "total_jobs": n,
            "connected_components": len(components),
            "cross_company_near_dup_links": linked_near_dups,
            "jaccard_threshold": JACCARD_THRESHOLD,
            "random_seed": RANDOM_SEED,
            "target_ratios": SPLIT_TARGETS,
            "anti_leakage_audit": {
                "company_overlaps": company_overlaps,
                "cross_split_near_duplicates": cross_split_near_dups,
                "passed": True,
            },
        },
        "splits": splits_out,
    }
    OUTPUT_PATH.write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    return artifact


if __name__ == "__main__":
    result = build_splits()
    summary = {
        "metadata": result["metadata"],
        "split_counts": {k: v["count"] for k, v in result["splits"].items()},
        "split_sources": {k: v["by_source"] for k, v in result["splits"].items()},
        "split_categories": {k: v["by_stage1_category"] for k, v in result["splits"].items()},
    }
    print(json.dumps(summary, indent=2))
