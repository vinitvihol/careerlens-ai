from dataclasses import dataclass
import math
import re
from typing import Any, Literal

from app.services.matching.config import BM25_SATURATION_K

BM25EngineType = Literal["bm25s", "okapi_bm25_fallback"]

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[+#./-][a-z0-9+#]+)*[+#]*")
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "their",
        "this",
        "to",
        "was",
        "were",
        "will",
        "with",
        "you",
        "your",
        "we",
        "our",
    }
)


@dataclass(frozen=True)
class BM25Result:
    """Normalized [0.0, 1.0) BM25 keyword scores and active engine metadata."""

    scores: list[float]
    engine: BM25EngineType
    fallback_reason: str | None = None


@dataclass(frozen=True)
class BM25CatalogIndex:
    """Pre-tokenized, reusable BM25 index built over public job catalog texts."""

    num_docs: int
    doc_tokens_list: list[list[str]]
    retriever: Any | None
    engine: BM25EngineType
    fallback_reason: str | None = None


def tokenize_for_bm25(text: str | None) -> list[str]:
    """
    Tokenize text into lowercase technical-friendly terms while removing stopwords.
    Preserves tokens like c++, c#, node.js, next.js, ci/cd, and .net.
    """
    if not text:
        return []
    tokens: list[str] = []
    for match in _TOKEN_RE.findall(text.lower()):
        cleaned = match.strip(".-/")
        if not cleaned or cleaned in _STOPWORDS:
            continue
        if len(cleaned) == 1 and cleaned not in {"c", "r"}:
            continue
        tokens.append(cleaned)
    return tokens


def _saturate_bm25_score(raw_score: float) -> float:
    """Map non-negative raw BM25 relevance into [0.0, 1.0) smoothly."""
    if not math.isfinite(raw_score) or raw_score <= 0.0:
        return 0.0
    return round(raw_score / (raw_score + BM25_SATURATION_K), 4)


def _compute_okapi_bm25_fallback(
    query_tokens: list[str],
    doc_tokens_list: list[list[str]],
    *,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[float]:
    """Deterministic pure-Python Lucene-style Okapi BM25 fallback."""
    num_docs = len(doc_tokens_list)
    if num_docs == 0 or not query_tokens:
        return [0.0] * num_docs

    doc_lengths = [len(tokens) for tokens in doc_tokens_list]
    non_empty_lengths = [length for length in doc_lengths if length > 0]
    if not non_empty_lengths:
        return [0.0] * num_docs
    avg_dl = sum(non_empty_lengths) / len(non_empty_lengths)

    unique_query_terms = list(dict.fromkeys(query_tokens))
    doc_freq: dict[str, int] = {}
    for term in unique_query_terms:
        doc_freq[term] = sum(1 for tokens in doc_tokens_list if term in tokens)

    raw_scores: list[float] = []
    for tokens, dl in zip(doc_tokens_list, doc_lengths):
        if dl == 0:
            raw_scores.append(0.0)
            continue
        tf_map: dict[str, int] = {}
        for tok in tokens:
            tf_map[tok] = tf_map.get(tok, 0) + 1

        score = 0.0
        for term in unique_query_terms:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            df = doc_freq[term]
            # Lucene BM25 IDF is strictly non-negative even on small corpora
            idf = math.log(1.0 + (num_docs - df + 0.5) / (df + 0.5))
            denom = tf + k1 * (1.0 - b + b * (dl / avg_dl))
            score += idf * ((tf * (k1 + 1.0)) / denom)
        raw_scores.append(score)

    return [_saturate_bm25_score(s) for s in raw_scores]


def probe_bm25_engine() -> tuple[BM25EngineType, str | None]:
    """Check whether bm25s is importable without executing heavy indexing."""
    try:
        import bm25s  # noqa: F401

        return "bm25s", None
    except Exception as exc:
        return "okapi_bm25_fallback", f"{type(exc).__name__}: {exc}"


def build_bm25_index(corpus_texts: list[str]) -> BM25CatalogIndex:
    """Build a reusable Lucene-style BM25 index over public job catalog texts."""
    num_docs = len(corpus_texts)
    if num_docs == 0:
        engine, reason = probe_bm25_engine()
        return BM25CatalogIndex(
            num_docs=0,
            doc_tokens_list=[],
            retriever=None,
            engine=engine,
            fallback_reason=reason,
        )

    doc_tokens_list = [tokenize_for_bm25(text) for text in corpus_texts]
    if not any(doc_tokens_list):
        engine, reason = probe_bm25_engine()
        return BM25CatalogIndex(
            num_docs=num_docs,
            doc_tokens_list=doc_tokens_list,
            retriever=None,
            engine=engine,
            fallback_reason=reason,
        )

    try:
        import bm25s

        safe_corpus = [
            tokens if tokens else ["__empty_document_token__"]
            for tokens in doc_tokens_list
        ]
        retriever = bm25s.BM25(method="lucene")
        retriever.index(safe_corpus, show_progress=False)
        return BM25CatalogIndex(
            num_docs=num_docs,
            doc_tokens_list=doc_tokens_list,
            retriever=retriever,
            engine="bm25s",
            fallback_reason=None,
        )
    except Exception as exc:
        return BM25CatalogIndex(
            num_docs=num_docs,
            doc_tokens_list=doc_tokens_list,
            retriever=None,
            engine="okapi_bm25_fallback",
            fallback_reason=f"{type(exc).__name__}: {exc}",
        )


def score_with_bm25_index(
    query_text: str | None,
    index: BM25CatalogIndex,
) -> BM25Result:
    """Score a candidate query against a pre-built public BM25CatalogIndex."""
    if index.num_docs == 0:
        return BM25Result(
            scores=[],
            engine=index.engine,
            fallback_reason=index.fallback_reason,
        )

    query_tokens = tokenize_for_bm25(query_text)
    if not query_tokens or not any(index.doc_tokens_list):
        return BM25Result(
            scores=[0.0] * index.num_docs,
            engine=index.engine,
            fallback_reason=index.fallback_reason,
        )

    if index.retriever is not None and index.engine == "bm25s":
        try:
            results, scores = index.retriever.retrieve(
                [query_tokens], k=index.num_docs, show_progress=False
            )
            ordered_raw = [0.0] * index.num_docs
            row_indices = results[0]
            row_scores = scores[0]
            for idx, raw_val in zip(row_indices, row_scores):
                doc_idx = int(idx)
                if 0 <= doc_idx < index.num_docs:
                    ordered_raw[doc_idx] = float(raw_val)
            return BM25Result(
                scores=[_saturate_bm25_score(val) for val in ordered_raw],
                engine="bm25s",
                fallback_reason=None,
            )
        except Exception as exc:
            fallback_scores = _compute_okapi_bm25_fallback(
                query_tokens, index.doc_tokens_list
            )
            return BM25Result(
                scores=fallback_scores,
                engine="okapi_bm25_fallback",
                fallback_reason=f"{type(exc).__name__}: {exc}",
            )

    fallback_scores = _compute_okapi_bm25_fallback(query_tokens, index.doc_tokens_list)
    return BM25Result(
        scores=fallback_scores,
        engine=index.engine,
        fallback_reason=index.fallback_reason,
    )


def compute_bm25_scores(
    query_text: str | None,
    corpus_texts: list[str],
) -> BM25Result:
    """
    Score a candidate query against a list of job corpus texts using BM25S,
    falling back to pure-Python Okapi BM25 if BM25S is unavailable or raises.
    """
    index = build_bm25_index(corpus_texts)
    return score_with_bm25_index(query_text, index)
