"""BM25 sparse retriever tailored for legal documents and citations.

Legal-aware tokenization:
- Preserves negations ('not', 'no', 'never', 'neither', 'nor', 'without', 'unless', 'except').
- Preserves section/article numbers, years, amounts, and hyphenated legal phrases.
- Supports persistent pickle save/load and strict metadata filtering.
"""

from __future__ import annotations

import pickle
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi

from vaidh.retrieval.filters import MetadataFilter
from vaidh.retrieval.retrieval_chunker import RetrievalChunk
from vaidh.utils.paths import assert_not_inside_data_root

# Keeps alphanumeric words, dotted/hyphenated refs (e.g., s.74, no-dues, 1963),
# while splitting punctuation cleanly. Does NOT drop negations!
_LEGAL_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-'.][a-z0-9]+)*")
_NON_CONTENT_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "a", "an", "of", "in", "to", "for", "on", "at", "by", "from",
        "as", "is", "are", "was", "were", "be", "been", "being", "that",
        "this", "these", "those", "it", "its", "or", "and", "with", "which",
    }
)


def tokenize_legal(text: str) -> list[str]:
    """Tokenize legal text while preserving negations, numbers, sections & case names."""
    raw_tokens = _LEGAL_TOKEN_RE.findall(text.lower())
    out: list[str] = []
    for tok in raw_tokens:
        if tok in _NON_CONTENT_STOPWORDS:
            continue
        out.append(tok)
        # Also emit split components of hyphenated compounds (e.g., 'no-dues' -> 'no', 'dues')
        if "-" in tok:
            for part in tok.split("-"):
                if part and part not in _NON_CONTENT_STOPWORDS:
                    out.append(part)
    return out


@dataclass(frozen=True)
class RetrievalHit:
    """Standard ranked search result carrying exact provenance."""

    rank: int
    score: float
    chunk: RetrievalChunk
    method: str
    bm25_rank: int | None = None
    bm25_score: float | None = None
    dense_rank: int | None = None
    dense_score: float | None = None


class BM25Retriever:
    """BM25Okapi index over RetrievalChunk records with strict metadata filtering."""

    def __init__(self, chunks: list[RetrievalChunk], *, k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self._meta_list: list[dict[str, Any]] = [c.to_metadata() for c in chunks]
        tokenized = [tokenize_legal(f"{c.title} {c.text}") for c in chunks]
        self._bm25 = BM25Okapi(tokenized, k1=k1, b=b)

    def search(
        self,
        query: str,
        *,
        top_k: int = 20,
        metadata_filter: MetadataFilter | None = None,
    ) -> list[RetrievalHit]:
        """Score all chunks against `query`, apply `metadata_filter`, return top_k."""
        if not isinstance(query, str) or not query.strip() or not self.chunks:
            return []
        query = query.replace("\x00", " ")
        q_tokens = tokenize_legal(query)
        if not q_tokens:
            return []
        scores = np.asarray(self._bm25.get_scores(q_tokens), dtype=np.float64)
        active_filter = metadata_filter or MetadataFilter()

        # Restrict strictly to allowed metadata indices before sorting top-K
        allowed_idx = [i for i, meta in enumerate(self._meta_list) if active_filter.matches(meta)]
        if not allowed_idx:
            return []
        idx_arr = np.asarray(allowed_idx, dtype=np.int64)
        sub_scores = scores[idx_arr]
        order = np.argsort(-sub_scores, kind="mergesort")[:top_k]

        hits: list[RetrievalHit] = []
        for rank, pos in enumerate(order, start=1):
            orig_i = int(idx_arr[pos])
            sc = float(sub_scores[pos])
            hits.append(
                RetrievalHit(
                    rank=rank,
                    score=sc,
                    chunk=self.chunks[orig_i],
                    method="bm25",
                    bm25_rank=rank,
                    bm25_score=sc,
                )
            )
        return hits

    def save(self, path: str | Path) -> Path:
        """Persist BM25 index & chunk references cleanly outside original data."""
        target = assert_not_inside_data_root(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb") as fh:
            pickle.dump({"k1": self.k1, "b": self.b, "bm25": self._bm25}, fh)
        return target

    @classmethod
    def load(cls, path: str | Path, chunks: list[RetrievalChunk]) -> "BM25Retriever":
        """Load a persisted BM25 index aligned to `chunks`."""
        with Path(path).open("rb") as fh:
            payload = pickle.load(fh)
        obj = cls.__new__(cls)
        obj.chunks = chunks
        obj.k1 = float(payload["k1"])
        obj.b = float(payload["b"])
        obj._bm25 = payload["bm25"]
        obj._meta_list = [c.to_metadata() for c in chunks]
        return obj
