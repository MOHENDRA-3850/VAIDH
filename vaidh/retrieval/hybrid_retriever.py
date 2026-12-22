"""Hybrid retriever combining BM25 and Dense results via Reciprocal Rank Fusion (RRF).

Preserves:
- Original BM25 rank & score
- Original Dense rank & score
- Exact chunk/document provenance & metadata filters
- Deduplication of heavily overlapping same-document chunks
"""

from __future__ import annotations

from vaidh.retrieval.bm25_retriever import BM25Retriever, RetrievalHit
from vaidh.retrieval.dense_retriever import DenseRetriever
from vaidh.retrieval.filters import MetadataFilter
from vaidh.retrieval.retrieval_chunker import RetrievalChunk


def _span_overlap_ratio(a: RetrievalChunk, b: RetrievalChunk) -> float:
    """Overlap divided by shorter chunk length (only meaningful within same document)."""
    if a.document_id != b.document_id:
        return 0.0
    inter = max(0, min(a.offset_end, b.offset_end) - max(a.offset_start, b.offset_start))
    if inter == 0:
        return 0.0
    shorter = min(a.offset_end - a.offset_start, b.offset_end - b.offset_start)
    return inter / max(shorter, 1)


class HybridRetriever:
    """Reciprocal Rank Fusion (RRF) over full BM25 and full Dense indexes."""

    def __init__(
        self,
        bm25: BM25Retriever,
        dense: DenseRetriever,
        *,
        rrf_k: int = 60,
        candidate_pool: int = 100,
        dedup_overlap_ratio: float = 0.65,
    ) -> None:
        self.bm25 = bm25
        self.dense = dense
        self.rrf_k = rrf_k
        self.candidate_pool = candidate_pool
        self.dedup_overlap_ratio = dedup_overlap_ratio

    def fuse(
        self,
        bm25_hits: list[RetrievalHit],
        dense_hits: list[RetrievalHit],
        *,
        top_k: int = 20,
    ) -> list[RetrievalHit]:
        """Deterministically fuse pre-ranked BM25 and Dense hits using RRF."""
        combined: dict[str, dict[str, object]] = {}

        for hit in bm25_hits:
            cid = hit.chunk.chunk_id
            combined[cid] = {
                "chunk": hit.chunk,
                "rrf_score": 1.0 / (self.rrf_k + hit.rank),
                "bm25_rank": hit.rank,
                "bm25_score": hit.score,
                "dense_rank": None,
                "dense_score": None,
            }

        for hit in dense_hits:
            cid = hit.chunk.chunk_id
            add_score = 1.0 / (self.rrf_k + hit.rank)
            if cid in combined:
                combined[cid]["rrf_score"] = float(combined[cid]["rrf_score"]) + add_score
                combined[cid]["dense_rank"] = hit.rank
                combined[cid]["dense_score"] = hit.score
            else:
                combined[cid] = {
                    "chunk": hit.chunk,
                    "rrf_score": add_score,
                    "bm25_rank": None,
                    "bm25_score": None,
                    "dense_rank": hit.rank,
                    "dense_score": hit.score,
                }

        # Stable tie-breaking: RRF score desc, best individual rank asc, chunk_id asc
        ordered = sorted(
            combined.values(),
            key=lambda item: (
                -float(item["rrf_score"]),
                min(
                    int(item["bm25_rank"]) if item["bm25_rank"] is not None else 10**9,
                    int(item["dense_rank"]) if item["dense_rank"] is not None else 10**9,
                ),
                item["chunk"].chunk_id,  # type: ignore[union-attr]
            ),
        )

        selected: list[RetrievalHit] = []
        for item in ordered:
            chunk = item["chunk"]
            assert isinstance(chunk, RetrievalChunk)
            if self.dedup_overlap_ratio < 1.0 and any(
                _span_overlap_ratio(chunk, existing.chunk) >= self.dedup_overlap_ratio
                for existing in selected
            ):
                continue
            rank = len(selected) + 1
            selected.append(
                RetrievalHit(
                    rank=rank,
                    score=float(item["rrf_score"]),
                    chunk=chunk,
                    method="hybrid_rrf",
                    bm25_rank=item["bm25_rank"],    # type: ignore[arg-type]
                    bm25_score=item["bm25_score"],  # type: ignore[arg-type]
                    dense_rank=item["dense_rank"],  # type: ignore[arg-type]
                    dense_score=item["dense_score"],# type: ignore[arg-type]
                )
            )
            if len(selected) >= top_k:
                break
        return selected

    def search(
        self,
        query: str,
        *,
        top_k: int = 20,
        metadata_filter: MetadataFilter | None = None,
        local_files_only: bool = False,
    ) -> list[RetrievalHit]:
        """Run filtered BM25 + Dense search and combine with RRF."""
        pool = max(self.candidate_pool, top_k)
        bm25_hits = self.bm25.search(query, top_k=pool, metadata_filter=metadata_filter)
        dense_hits = self.dense.search(
            query,
            top_k=pool,
            metadata_filter=metadata_filter,
            local_files_only=local_files_only,
        )
        return self.fuse(bm25_hits, dense_hits, top_k=top_k)
