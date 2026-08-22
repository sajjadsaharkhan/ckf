"""Description similarity for the duplicate detector (M2 / V203).

Descriptions are one sentence, which makes them unusually good input for a
cheap lexical measure: there is little text to dilute the signal. CKF
therefore ships a dependency-free weighted token measure as the default
rather than requiring an embedding model in CI.

If a project wants embeddings, ``thresholds.similarity_backend: embedding``
plus an importable ``sentence_transformers`` upgrades the measure. When the
backend is requested but unavailable, the fallback is used and *says so* in
the report rather than silently passing.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "how", "in", "into", "is", "it", "its", "of", "on", "or", "that", "the", "their",
    "there", "these", "this", "to", "was", "were", "what", "when", "which", "who",
    "why", "will", "with", "we", "our", "us", "not", "no", "than", "then", "over",
    "under", "must", "should", "may", "can", "does", "do", "each", "one", "per",
}

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]+")


def tokenize(text: str) -> List[str]:
    tokens = [token.lower() for token in _TOKEN_RE.findall(text or "")]
    return [_stem(token) for token in tokens if token not in _STOPWORDS and len(token) > 2]


def _stem(token: str) -> str:
    """A deliberately crude suffix stripper — enough to match plurals and gerunds."""
    for suffix in ("ations", "ation", "ing", "ies", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            base = token[: -len(suffix)]
            if suffix == "ies":
                return base + "y"
            return base
    return token


class SimilarityIndex:
    """TF-IDF cosine over a fixed set of short documents."""

    def __init__(self, texts: Sequence[str]):
        self.token_sets: List[Counter] = [Counter(tokenize(text)) for text in texts]
        document_frequency: Counter = Counter()
        for counts in self.token_sets:
            document_frequency.update(counts.keys())
        total = max(len(self.token_sets), 1)
        self.idf: Dict[str, float] = {
            token: math.log((total + 1) / (frequency + 1)) + 1.0
            for token, frequency in document_frequency.items()
        }
        self.vectors: List[Dict[str, float]] = [self._vector(counts) for counts in self.token_sets]

    def _vector(self, counts: Counter) -> Dict[str, float]:
        vector = {token: (1.0 + math.log(count)) * self.idf.get(token, 1.0) for token, count in counts.items()}
        norm = math.sqrt(sum(value * value for value in vector.values())) or 1.0
        return {token: value / norm for token, value in vector.items()}

    def similarity(self, left: int, right: int) -> float:
        first, second = self.vectors[left], self.vectors[right]
        if len(first) > len(second):
            first, second = second, first
        return sum(value * second.get(token, 0.0) for token, value in first.items())

    def pairs_above(self, threshold: float) -> List[Tuple[int, int, float]]:
        out: List[Tuple[int, int, float]] = []
        for left in range(len(self.vectors)):
            for right in range(left + 1, len(self.vectors)):
                score = self.similarity(left, right)
                if score >= threshold:
                    out.append((left, right, score))
        return out


def build_index(texts: Sequence[str], backend: str = "lexical") -> Tuple[SimilarityIndex, Optional[str]]:
    """Return an index and an optional degradation note for the report."""
    if backend == "embedding":
        try:  # pragma: no cover - optional dependency
            import sentence_transformers  # noqa: F401
        except Exception:
            return SimilarityIndex(texts), (
                "similarity_backend 'embedding' requested but sentence_transformers is "
                "unavailable; using the lexical fallback"
            )
        return _EmbeddingIndex(texts), None  # type: ignore[return-value]
    return SimilarityIndex(texts), None


class _EmbeddingIndex(SimilarityIndex):  # pragma: no cover - optional dependency
    def __init__(self, texts: Sequence[str]):
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer("all-MiniLM-L6-v2")
        raw = model.encode(list(texts), normalize_embeddings=True)
        self.vectors = [dict(enumerate(row.tolist())) for row in raw]  # type: ignore[assignment]
        self.idf = {}
        self.token_sets = []


def overlap(left: str, right: str) -> float:
    """Plain Jaccard token overlap, used by the section-cohesion check (S3)."""
    first, second = set(tokenize(left)), set(tokenize(right))
    if not first or not second:
        return 0.0
    return len(first & second) / len(first | second)


def contains_term(text: str, term: str) -> bool:
    """Whole-word, case-insensitive containment used by terminology checks."""
    if not term:
        return False
    pattern = r"\b" + re.escape(term.strip()) + r"\b"
    return re.search(pattern, text or "", re.IGNORECASE) is not None


def count_occurrences(text: str, term: str) -> int:
    if not term:
        return 0
    pattern = r"\b" + re.escape(term.strip()) + r"\b"
    return len(re.findall(pattern, text or "", re.IGNORECASE))
