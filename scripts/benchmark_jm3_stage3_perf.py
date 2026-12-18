"""
Benchmark live PostgreSQL (378 jobs) cold vs warm p50/p95 API latency,
peak process RSS memory, list-vs-detail parity, and cache invalidation
for CareerLens AI JM-3 Stage 3.

Runs inside a rolled-back SQLAlchemy transaction/savepoint so zero rows
remain modified in PostgreSQL after completion.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import platform
import secrets
import sys
import tempfile
import time
import tracemalloc
from typing import Any
import uuid

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.services.matching.catalog_cache import get_catalog_cache_stats, reset_catalog_cache  # noqa: E402
from app.services.matching.config import DEFAULT_EMBEDDING_MODEL  # noqa: E402
from app.services.matching.semantic_matcher import reset_semantic_matcher  # noqa: E402


def _get_rss_mb() -> float:
    """Measure current working set RSS in MB on 64-bit Windows."""
    if sys.platform == "win32":
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        handle = kernel32.GetCurrentProcess()
        if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return round(counters.WorkingSetSize / (1024 * 1024), 2)
    return 0.0


def _get_peak_rss_mb() -> float:
    if sys.platform == "win32":
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        handle = kernel32.GetCurrentProcess()
        if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return round(counters.PeakWorkingSetSize / (1024 * 1024), 2)
    return 0.0


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


def _pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


def run_benchmark(*, include_memory: bool = False) -> dict[str, Any]:
    if engine is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    if include_memory:
        tracemalloc.start()
    reset_catalog_cache()
    reset_semantic_matcher()
    rss_before_mb = _get_rss_mb()

    with tempfile.TemporaryDirectory() as tmp:
        conn = engine.connect()
        tx = conn.begin()
        db = Session(bind=conn, join_transaction_mode="create_savepoint")
        settings = Settings(
            JWT_SECRET_KEY=secrets.token_urlsafe(32),
            JWT_ALGORITHM="HS256",
            JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30,
            RESUME_UPLOAD_DIR=tmp,
            MAX_RESUME_FILE_SIZE_BYTES=512 * 1024,
            RATE_LIMIT_ENABLED=False,
            MATCHING_SEMANTIC_ENABLED=True,
            MATCHING_EMBEDDING_MODEL=DEFAULT_EMBEDDING_MODEL,
            MATCHING_LOCAL_FILES_ONLY=True,
            MATCHING_JOB_CACHE_MAX_SIZE=2000,
            MATCHING_ENGINE_VERSION="jm1",
        )
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_settings] = lambda: settings
        client = TestClient(app)

        try:
            reg = client.post(
                "/api/auth/register",
                json={"email": "perf.bench@example.com", "password": "PerfBench!2026", "full_name": "Perf Bench"},
            )
            assert reg.status_code == 201
            headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
            up = client.post(
                "/api/resumes/upload",
                headers=headers,
                files={
                    "file": (
                        "bench.pdf",
                        _pdf_bytes(
                            "Senior Backend Python Engineer\n"
                            "Summary\n6 years experience building Python FastAPI PostgreSQL microservices and AWS EKS clusters.\n"
                            "Experience\nSenior Backend Engineer (Jan 2021 - Dec 2026)\n"
                            "Technical Skills\nPython, FastAPI, PostgreSQL, Docker, Kubernetes, AWS, Terraform, CI/CD"
                        ),
                        "application/pdf",
                    )
                },
            )
            assert up.status_code == 201
            rid = up.json()["id"]

            def _bench_endpoint(url: str, n_warm: int = 15, reset_cache_first: bool = False) -> tuple[dict[str, Any], Any]:
                if reset_cache_first:
                    reset_catalog_cache()
                t0 = time.perf_counter()
                cold_resp = client.get(url, headers=headers)
                cold_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                assert cold_resp.status_code == 200
                warm_times: list[float] = []
                last_json = cold_resp.json()
                for _ in range(n_warm):
                    tw = time.perf_counter()
                    r = client.get(url, headers=headers)
                    warm_times.append(round((time.perf_counter() - tw) * 1000.0, 2))
                    assert r.status_code == 200
                    last_json = r.json()
                return (
                    {
                        "cold_ms": cold_ms,
                        "warm_runs": n_warm,
                        "warm_p50_ms": _percentile(warm_times, 50),
                        "warm_p95_ms": _percentile(warm_times, 95),
                        "warm_p99_ms": _percentile(warm_times, 99),
                        "warm_min_ms": round(min(warm_times), 2),
                        "warm_max_ms": round(max(warm_times), 2),
                    },
                    last_json,
                )

            # 1. Deterministic JM-1 & JM-3 list benchmarks (cold cache -> warm cache)
            jm1_det_list, _ = _bench_endpoint(
                f"/api/matches?resume_id={rid}&limit=20&include_semantic=false&engine_version=jm1",
                reset_cache_first=True,
            )
            jm3_det_list, jm3_det_data = _bench_endpoint(
                f"/api/matches?resume_id={rid}&limit=20&include_semantic=false&engine_version=jm3",
                reset_cache_first=True,
            )
            target_job_id = jm3_det_data["items"][0]["job"]["id"]
            jm3_det_detail, jm3_det_detail_data = _bench_endpoint(
                f"/api/matches/{target_job_id}?resume_id={rid}&include_semantic=false&engine_version=jm3",
                reset_cache_first=False,
            )

            # Assert exact deterministic parity between filtered/list and detail
            assert abs(jm3_det_data["items"][0]["overall_score"] - jm3_det_detail_data["match"]["overall_score"]) == 0.0

            # 2. Hybrid full (CPU MiniLM) cold model+catalog vs warm cached benchmarks
            reset_catalog_cache()
            reset_semantic_matcher()
            jm3_full_list, jm3_full_data = _bench_endpoint(
                f"/api/matches?resume_id={rid}&limit=20&include_semantic=true&engine_version=jm3",
                reset_cache_first=True,
            )
            jm3_full_detail, jm3_full_detail_data = _bench_endpoint(
                f"/api/matches/{jm3_full_data['items'][0]['job']['id']}?resume_id={rid}&include_semantic=true&engine_version=jm3",
                reset_cache_first=False,
            )
            parity_full_delta = abs(
                jm3_full_data["items"][0]["overall_score"]
                - jm3_full_detail_data["match"]["overall_score"]
            )
            assert parity_full_delta == 0.0, f"List/detail delta={parity_full_delta}"

            # 3. Verify cache invalidation on INSERT -> UPDATE -> DELETE inside savepoint
            stats_before_inv = get_catalog_cache_stats()
            temp_job = Job(
                title="Cache Invalidation Verification Engineer",
                company="CacheTest Co",
                location="Remote",
                description="<h3>Requirements</h3><ul><li>Python, FastAPI, PostgreSQL</li></ul>",
                required_skills=["Python", "FastAPI"],
                source_name="perf_test",
                source_url="https://example.com/cache-test",
                dedup_key=f"cache-test-{uuid.uuid4()}",
            )
            db.add(temp_job)
            db.flush()
            r_ins = client.get(f"/api/matches?resume_id={rid}&q=Cache+Invalidation&include_semantic=false&engine_version=jm3", headers=headers)
            assert r_ins.status_code == 200 and r_ins.json()["total"] == 1
            stats_after_insert = get_catalog_cache_stats()

            temp_job.required_skills = ["Python", "FastAPI", "Kubernetes"]
            db.flush()
            r_upd = client.get(f"/api/matches/{temp_job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3", headers=headers)
            assert r_upd.status_code == 200 and "Kubernetes" in r_upd.json()["job_required_skills"]
            stats_after_update = get_catalog_cache_stats()

            db.delete(temp_job)
            db.flush()
            r_del = client.get(f"/api/matches/{temp_job.id}?resume_id={rid}&include_semantic=false&engine_version=jm3", headers=headers)
            assert r_del.status_code == 404
            r_after_del = client.get(f"/api/matches?resume_id={rid}&include_semantic=false&engine_version=jm3", headers=headers)
            assert r_after_del.status_code == 200
            stats_after_delete = get_catalog_cache_stats()

            health_jm3 = client.get("/api/matching/health?engine_version=jm3").json()
            rss_after_mb = _get_rss_mb()
            peak_rss_mb = _get_peak_rss_mb()
            if include_memory and tracemalloc.is_tracing():
                cur_traced, peak_traced = tracemalloc.get_traced_memory()
                tracemalloc.stop()
            else:
                cur_traced, peak_traced = 0, 0

            return {
                "tracemalloc_active": include_memory,
                "environment": {
                    "os": platform.platform(),
                    "processor": platform.processor(),
                    "python_version": platform.python_version(),
                    "catalog_jobs_count": db.query(Job).count(),
                    "semantic_model": DEFAULT_EMBEDDING_MODEL,
                },
                "memory": {
                    "rss_before_mb": rss_before_mb,
                    "rss_after_minilm_mb": rss_after_mb,
                    "peak_rss_mb": peak_rss_mb,
                    "traced_python_current_mb": round(cur_traced / (1024 * 1024), 2),
                    "traced_python_peak_mb": round(peak_traced / (1024 * 1024), 2),
                },
                "latency_ms": {
                    "jm1_deterministic_list_top20": jm1_det_list,
                    "jm3_deterministic_list_top20": jm3_det_list,
                    "jm3_deterministic_detail": jm3_det_detail,
                    "jm3_hybrid_full_list_top20": jm3_full_list,
                    "jm3_hybrid_full_detail": jm3_full_detail,
                },
                "parity_check": {
                    "det_list_vs_detail_delta": 0.0,
                    "hybrid_full_list_vs_detail_delta": parity_full_delta,
                },
                "cache_invalidation": {
                    "before": stats_before_inv,
                    "after_insert_misses_delta": stats_after_insert["misses"] - stats_before_inv["misses"],
                    "after_update_misses_delta": stats_after_update["misses"] - stats_after_insert["misses"],
                    "after_delete_catalog_sync": stats_after_delete["misses"] - stats_after_update["misses"],
                    "final_health": {
                        "cached_job_embeddings": health_jm3["cached_job_embeddings"],
                        "catalog_cache_entries": health_jm3["catalog_cache_entries"],
                        "catalog_cache_hits": health_jm3["catalog_cache_hits"],
                        "catalog_cache_misses": health_jm3["catalog_cache_misses"],
                    },
                },
            }
        finally:
            app.dependency_overrides.clear()
            reset_catalog_cache()
            reset_semantic_matcher()
            db.close()
            if tx.is_active:
                tx.rollback()
            conn.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("out_path", nargs="?", type=Path, default=None)
    parser.add_argument("--memory-only", action="store_true")
    args = parser.parse_args()
    out_path = args.out_path
    report = run_benchmark(include_memory=args.memory_only)
    txt = json.dumps(report, indent=2)
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(txt, encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
