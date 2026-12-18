from collections import OrderedDict
from dataclasses import dataclass
import hashlib
import logging
import threading
import time
from typing import Any, Literal

from app.core.config import Settings

logger = logging.getLogger(__name__)

SemanticState = Literal["not_loaded", "loading", "ready", "unavailable", "disabled"]


@dataclass(frozen=True)
class SemanticBatchResult:
    """Result of semantic similarity scoring for a batch of jobs."""

    scores: dict[str, float | None]
    state: SemanticState
    available: bool
    degraded_reason: str | None = None


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class SemanticMatcher:
    """
    Lazy, thread-safe CPU semantic similarity engine backed by Sentence Transformers.

    Security & operational invariants:
    - Never imports torch/sentence-transformers or downloads weights on __init__.
    - Runs strictly on CPU (device="cpu").
    - Caches public job catalog embeddings only (keyed by job_id + content hash + model).
    - Never caches private resume embeddings in any shared cache.
    - Degrades gracefully when disabled or unavailable without fabricating scores.
    """

    def __init__(
        self,
        *,
        model_name: str,
        enabled: bool = True,
        local_files_only: bool = False,
        max_cache_size: int = 2000,
        retry_cooldown_seconds: int = 300,
    ) -> None:
        self.model_name = model_name
        self.enabled = enabled
        self.local_files_only = local_files_only
        self.max_cache_size = max_cache_size
        self.retry_cooldown_seconds = max(0, retry_cooldown_seconds)

        self._lock = threading.Lock()
        self._state: SemanticState = "not_loaded" if enabled else "disabled"
        self._model: Any = None
        self._last_error: str | None = (
            None if enabled else "Semantic matching is disabled by configuration."
        )
        self._last_failure_monotonic: float | None = None
        # Keyed by (job_id, sha256(job_text), model_name)
        self._job_cache: OrderedDict[tuple[str, str, str], Any] = OrderedDict()

    @property
    def state(self) -> SemanticState:
        return self._state

    def get_health_snapshot(self) -> dict[str, Any]:
        """Return current readiness state without triggering a lazy model load."""
        with self._lock:
            return {
                "model_id": self.model_name,
                "enabled": self.enabled,
                "state": self._state,
                "ready": self._state == "ready",
                "degraded_reason": self._last_error,
                "cached_job_embeddings": len(self._job_cache),
            }

    def _ensure_loaded(self) -> Any | None:
        if not self.enabled:
            return None
        with self._lock:
            if self._model is not None and self._state == "ready":
                return self._model
            if self._state == "unavailable":
                if (
                    self.retry_cooldown_seconds > 0
                    and self._last_failure_monotonic is not None
                    and (time.monotonic() - self._last_failure_monotonic)
                    >= self.retry_cooldown_seconds
                ):
                    logger.info(
                        "Retrying previously unavailable semantic model '%s' after cooldown.",
                        self.model_name,
                    )
                else:
                    return None

            self._state = "loading"
            try:
                from sentence_transformers import SentenceTransformer

                model = SentenceTransformer(
                    self.model_name,
                    device="cpu",
                    local_files_only=self.local_files_only,
                )
                self._model = model
                self._state = "ready"
                self._last_error = None
                self._last_failure_monotonic = None
                return self._model
            except Exception as exc:
                self._model = None
                self._state = "unavailable"
                self._last_failure_monotonic = time.monotonic()
                self._last_error = (
                    f"Semantic model unavailable ({type(exc).__name__}): {exc}"
                )
                logger.warning(
                    "CareerLens matching running in degraded mode; semantic model '%s' failed to load: %s",
                    self.model_name,
                    type(exc).__name__,
                )
                return None

    def _get_cached_job_embedding(
        self, job_id: str, text_hash: str
    ) -> Any | None:
        key = (job_id, text_hash, self.model_name)
        with self._lock:
            vec = self._job_cache.get(key)
            if vec is not None:
                self._job_cache.move_to_end(key)
            return vec

    def _put_cached_job_embedding(
        self, job_id: str, text_hash: str, vector: Any
    ) -> None:
        key = (job_id, text_hash, self.model_name)
        with self._lock:
            # Evict stale content-hash entries for the same job_id first
            stale_keys = [
                existing_key
                for existing_key in self._job_cache
                if existing_key[0] == job_id and existing_key != key
            ]
            for stale_key in stale_keys:
                del self._job_cache[stale_key]

            self._job_cache[key] = vector
            self._job_cache.move_to_end(key)
            while len(self._job_cache) > self.max_cache_size:
                self._job_cache.popitem(last=False)

    def score_jobs(
        self,
        resume_text: str | None,
        jobs: list[tuple[str, str]],
        *,
        include_semantic: bool = True,
        precomputed_hashes: dict[str, str] | None = None,
    ) -> SemanticBatchResult:
        """
        Compute cosine similarity scores in [0.0, 1.0] for each (job_id, job_text).
        Returns None scores when semantic matching is disabled, unavailable, or skipped.
        """
        empty_scores: dict[str, float | None] = {job_id: None for job_id, _ in jobs}

        if not jobs:
            snap = self.get_health_snapshot()
            return SemanticBatchResult(
                scores={},
                state=snap["state"],
                available=snap["ready"],
                degraded_reason=snap["degraded_reason"],
            )

        if not self.enabled or not include_semantic:
            reason = (
                "Semantic matching is disabled by configuration."
                if not self.enabled
                else "Semantic matching skipped by request parameter."
            )
            return SemanticBatchResult(
                scores=empty_scores,
                state=self._state,
                available=False,
                degraded_reason=reason,
            )

        if not resume_text or not resume_text.strip():
            return SemanticBatchResult(
                scores=empty_scores,
                state=self._state,
                available=False,
                degraded_reason="Insufficient resume text for semantic encoding.",
            )

        model = self._ensure_loaded()
        if model is None:
            return SemanticBatchResult(
                scores=empty_scores,
                state=self._state,
                available=False,
                degraded_reason=self._last_error,
            )

        try:
            import numpy as np

            # Encode private resume on demand (never stored in shared cache)
            resume_vec = model.encode(
                [resume_text],
                batch_size=1,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )[0]

            job_vectors: dict[str, Any] = {}
            uncached_items: list[tuple[str, str, str]] = []
            resolved_items: list[tuple[str, str, str]] = []

            for job_id, job_text in jobs:
                clean_text = (job_text or "").strip()
                if not clean_text:
                    continue
                text_hash = (
                    precomputed_hashes.get(job_id) if precomputed_hashes is not None else None
                )
                if text_hash is None:
                    text_hash = _hash_text(clean_text)
                resolved_items.append((job_id, text_hash, clean_text))

            with self._lock:
                for job_id, text_hash, clean_text in resolved_items:
                    key = (job_id, text_hash, self.model_name)
                    cached = self._job_cache.get(key)
                    if cached is not None:
                        job_vectors[job_id] = cached
                    else:
                        uncached_items.append((job_id, text_hash, clean_text))

            if uncached_items:
                encoded_batch = model.encode(
                    [item[2] for item in uncached_items],
                    batch_size=32,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )
                for (job_id, text_hash, _text), vec in zip(
                    uncached_items, encoded_batch
                ):
                    self._put_cached_job_embedding(job_id, text_hash, vec)
                    job_vectors[job_id] = vec

            scores: dict[str, float | None] = {}
            ordered_ids: list[str] = []
            ordered_vecs: list[Any] = []
            for job_id, _job_text in jobs:
                vec = job_vectors.get(job_id)
                if vec is None:
                    scores[job_id] = None
                else:
                    ordered_ids.append(job_id)
                    ordered_vecs.append(vec)

            if ordered_vecs:
                matrix = np.asarray(ordered_vecs)
                sims = matrix @ resume_vec
                for job_id, cosine_raw in zip(ordered_ids, sims.tolist()):
                    clamped = max(0.0, min(1.0, float(cosine_raw)))
                    scores[job_id] = round(clamped, 4)

            return SemanticBatchResult(
                scores=scores,
                state=self._state,
                available=True,
                degraded_reason=None,
            )
        except Exception as exc:
            logger.warning(
                "Semantic inference failed during request (%s); degrading cleanly.",
                type(exc).__name__,
            )
            with self._lock:
                self._model = None
                self._state = "unavailable"
                self._last_failure_monotonic = time.monotonic()
                self._last_error = f"Semantic inference failed ({type(exc).__name__})."
            return SemanticBatchResult(
                scores=empty_scores,
                state="unavailable",
                available=False,
                degraded_reason=f"Semantic inference failed ({type(exc).__name__}).",
            )


_matcher_lock = threading.Lock()
_matcher_instance: SemanticMatcher | None = None
_matcher_signature: tuple[str, bool, bool, int, int] | None = None


def get_semantic_matcher(settings: Settings) -> SemanticMatcher:
    """Return a lazy process-wide SemanticMatcher bound to the active Settings."""
    global _matcher_instance, _matcher_signature
    retry_cooldown = getattr(settings, "MATCHING_SEMANTIC_RETRY_COOLDOWN_SECONDS", 300)
    signature = (
        settings.MATCHING_EMBEDDING_MODEL,
        settings.MATCHING_SEMANTIC_ENABLED,
        settings.MATCHING_LOCAL_FILES_ONLY,
        settings.MATCHING_JOB_CACHE_MAX_SIZE,
        retry_cooldown,
    )
    with _matcher_lock:
        if _matcher_instance is None or _matcher_signature != signature:
            _matcher_instance = SemanticMatcher(
                model_name=settings.MATCHING_EMBEDDING_MODEL,
                enabled=settings.MATCHING_SEMANTIC_ENABLED,
                local_files_only=settings.MATCHING_LOCAL_FILES_ONLY,
                max_cache_size=settings.MATCHING_JOB_CACHE_MAX_SIZE,
                retry_cooldown_seconds=retry_cooldown,
            )
            _matcher_signature = signature
        return _matcher_instance


def reset_semantic_matcher() -> None:
    """Reset the cached matcher singleton (intended for test isolation)."""
    global _matcher_instance, _matcher_signature
    with _matcher_lock:
        _matcher_instance = None
        _matcher_signature = None
