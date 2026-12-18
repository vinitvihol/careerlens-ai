"""
Thread-safe in-memory cache for PUBLIC job catalog matching artifacts only.

Privacy & consistency guarantees:
- Stores ONLY public Job artifacts (skill profiles, occupation/seniority
  classifications, BM25 corpus/index, semantic text inputs).
- NEVER stores private user resumes, resume text, extracted employment data,
  or resume embeddings.
- Keyed by `(engine_version, taxonomy_version, scoring_version, catalog_fingerprint)`
  so any job INSERT, UPDATE, or DELETE automatically invalidates stale entries,
  and `/api/matches` + `/api/matches/{job_id}` read the exact same BM25 index.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
import hashlib
import threading
from typing import Any, Callable
import uuid

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.job import Job
from app.services.matching.bm25_matcher import BM25CatalogIndex


@dataclass(frozen=True)
class JobCatalogSnapshot:
    """Immutable snapshot of public matching artifacts for the entire Job table."""

    engine_version: str
    taxonomy_version: str
    scoring_version: str
    fingerprint: str
    job_ids: list[uuid.UUID]
    id_to_index: dict[uuid.UUID, int]
    profiles: list[Any]
    occupations: list[Any]
    seniorities: list[Any]
    bm25_corpus: list[str]
    bm25_index: BM25CatalogIndex
    semantic_inputs: list[tuple[str, str]]
    has_job_signals: list[bool]
    normalized_required_skills: list[list[str]] = field(default_factory=list)
    semantic_hashes: list[str] = field(default_factory=list)


def compute_catalog_fingerprint(db: Session) -> str:
    """
    Compute a deterministic fingerprint over all public Job rows so inserts,
    deletes, or content/skill edits invalidate cached snapshots cleanly.
    """
    dialect_name = db.bind.dialect.name if db.bind is not None else "unknown"
    if dialect_name == "postgresql":
        row = db.execute(
            text(
                """
                SELECT COUNT(*),
                       md5(
                           COALESCE(
                               string_agg(
                                   id::text || ':' ||
                                   COALESCE(updated_at::text, '') || ':' ||
                                   md5(
                                       COALESCE(title, '') || '|' ||
                                       COALESCE(company, '') || '|' ||
                                       COALESCE(location, '') || '|' ||
                                       COALESCE(employment_type, '') || '|' ||
                                       COALESCE(experience_level, '') || '|' ||
                                       COALESCE(description, '') || '|' ||
                                       COALESCE(required_skills::text, '')
                                   ),
                                   E'\\n' ORDER BY id
                               ),
                               ''
                           )
                       )
                FROM jobs
                """
            )
        ).one()
        return hashlib.sha256(f"{row[0]}:{row[1]}".encode("utf-8")).hexdigest()

    # Dialect-safe fallback
    rows = db.execute(
        select(
            Job.id,
            Job.updated_at,
            Job.title,
            Job.company,
            Job.location,
            Job.employment_type,
            Job.experience_level,
            func.length(Job.description),
            Job.required_skills,
        ).order_by(Job.id)
    ).all()
    hasher = hashlib.sha256()
    for row in rows:
        hasher.update(
            f"{row[0]}:{row[1]}:{row[2]}:{row[3]}:{row[4]}:{row[5]}:{row[6]}:{row[7]}:{row[8]}\n".encode(
                "utf-8"
            )
        )
    return hasher.hexdigest()


class JobCatalogCache:
    """Bounded thread-safe LRU cache for public JobCatalogSnapshot objects."""

    def __init__(self, max_entries: int = 8) -> None:
        self.max_entries = max(1, max_entries)
        self._lock = threading.Lock()
        self._entries: OrderedDict[tuple[str, str, str, str], JobCatalogSnapshot] = OrderedDict()
        self._hits = 0
        self._misses = 0

    def get_or_build(
        self,
        *,
        db: Session,
        engine_version: str,
        taxonomy_version: str,
        scoring_version: str,
        builder: Callable[[list[Job], str], JobCatalogSnapshot],
    ) -> tuple[JobCatalogSnapshot, bool]:
        """Return `(snapshot, cache_hit)` using live DB fingerprint verification."""
        fingerprint = compute_catalog_fingerprint(db)
        key = (engine_version, taxonomy_version, scoring_version, fingerprint)
        with self._lock:
            cached = self._entries.get(key)
            if cached is not None:
                self._entries.move_to_end(key)
                self._hits += 1
                return cached, True

        # Build outside the lock so concurrent requests don't serialize on heavy CPU work,
        # then insert idempotently under the lock.
        all_jobs = list(db.scalars(select(Job).order_by(Job.id)))
        snapshot = builder(all_jobs, fingerprint)

        with self._lock:
            stale_same_engine = [
                k
                for k in self._entries
                if k[0] == engine_version
                and k[1] == taxonomy_version
                and k[2] == scoring_version
                and k[3] != fingerprint
            ]
            for stale_key in stale_same_engine:
                del self._entries[stale_key]

            self._entries[key] = snapshot
            self._entries.move_to_end(key)
            while len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)
            self._misses += 1
        return snapshot, False

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "entries": len(self._entries),
                "hits": self._hits,
                "misses": self._misses,
            }

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._hits = 0
            self._misses = 0


_catalog_cache = JobCatalogCache(max_entries=8)


def get_catalog_cache() -> JobCatalogCache:
    return _catalog_cache


def get_catalog_cache_stats() -> dict[str, int]:
    return _catalog_cache.stats()


def reset_catalog_cache() -> None:
    """Clear public catalog cache (used in tests and explicit invalidation)."""
    _catalog_cache.clear()
