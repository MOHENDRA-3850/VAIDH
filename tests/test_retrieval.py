"""Stage 03 comprehensive tests for full-corpus loading, chunking, BM25, Dense, Hybrid,
metadata filters, client isolation, evidence provenance, Q01-Q10 evaluation & error handling.
"""

from __future__ import annotations

import json
from pathlib import Path

import faiss
import numpy as np
import pytest

from configs.settings import ARTIFACTS_DIR, DENSE_EMBEDDING_MODEL
from vaidh.evaluation.retrieval_evaluator import (
    derive_q10_question_from_petition,
    score_hits_against_references,
)
from vaidh.retrieval.bm25_retriever import BM25Retriever, RetrievalHit, tokenize_legal
from vaidh.retrieval.corpus_loader import load_full_corpus
from vaidh.retrieval.dense_retriever import DenseModelUnavailableError, DenseRetriever
from vaidh.retrieval.evidence_answer import build_evidence_answer
from vaidh.retrieval.filters import MetadataFilter
from vaidh.retrieval.hybrid_retriever import HybridRetriever
from vaidh.retrieval.retrieval_chunker import RetrievalChunk, chunk_corpus, chunk_document

STAGE03_DIR = ARTIFACTS_DIR / "stage03"


def _load_persisted_chunks() -> list[RetrievalChunk]:
    path = STAGE03_DIR / "retrieval_chunks.jsonl"
    rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [
        RetrievalChunk(
            chunk_id=r["chunk_id"],
            document_id=r["document_id"],
            case_family_id=r["case_family_id"],
            document_type=r["document_type"],
            title=r["title"],
            court=r["court"],
            decision_date=r["decision_date"],
            year=r["year"],
            split=r["split"],
            scope=r["scope"],
            matter_id=r["matter_id"],
            chunk_index=r["chunk_index"],
            offset_start=r["offset_start"],
            offset_end=r["offset_end"],
            text=r["text"],
            word_count=r["word_count"],
            doc_text_sha256=r["doc_text_sha256"],
            page_numbers=tuple(r["page_numbers"]),
        )
        for r in rows
    ]


def test_full_corpus_loading_and_integrity() -> None:
    docs, report = load_full_corpus(strict_verify=True)
    assert len(docs) == 244
    assert report["total_words"] == 1_000_000
    assert report["counts_by_type"] == {"judgment": 241, "statutory_extract": 3}
    assert report["integrity_passed"] is True
    assert report["duplicate_ids"] == []
    assert report["empty_documents"] == []
    assert report["private_records_present"] == []
    assert report["null_court_count"] == 3
    assert report["null_decision_date_count"] == 3


def test_retrieval_chunking_deterministic_and_exact_offsets() -> None:
    docs, _ = load_full_corpus(strict_verify=True)
    sample_docs = [d for d in docs if d.document_type == "statutory_extract"] + docs[:3]
    c1, stats1 = chunk_corpus(sample_docs, target_words=220, max_words=300, overlap_words=45)
    c2, stats2 = chunk_corpus(sample_docs, target_words=220, max_words=300, overlap_words=45)
    assert [c.chunk_id for c in c1] == [c.chunk_id for c in c2]
    assert stats1["unique_chunk_ids"] == stats1["total_chunks"]
    assert stats1["unique_documents_covered"] == len(sample_docs)

    doc_map = {d.document_id: d for d in sample_docs}
    for ch in c1:
        assert doc_map[ch.document_id].text[ch.offset_start : ch.offset_end] == ch.text
        assert ch.word_count > 0
        if ch.document_type == "statutory_extract":
            assert len(ch.page_numbers) >= 1


def test_legal_tokenizer_preserves_negations_and_sections() -> None:
    tokens = tokenize_legal("Section 74 penalty does not apply to a no-dues certificate.")
    assert "section" in tokens
    assert "74" in tokens
    assert "not" in tokens
    assert "no-dues" in tokens
    assert "no" in tokens
    assert "dues" in tokens


def test_bm25_search_and_metadata_filters() -> None:
    docs, _ = load_full_corpus(strict_verify=True)
    statutes = [d for d in docs if d.document_type == "statutory_extract"]
    subset = statutes + [d for d in docs if d.decision_date and d.decision_date > "2010-01-01"][:5] + [
        d for d in docs if d.decision_date and d.decision_date <= "2005-12-31"
    ][:5]
    chunks, _ = chunk_corpus(subset)
    bm25 = BM25Retriever(chunks)

    # Q09-style statutory_extract filter with null court/date must retain statute-contract-extract
    q09_filter = MetadataFilter(court=None, decision_date_to=None, document_type="statutory_extract")
    hits = bm25.search("Section 74 compensation penalty breach contract", top_k=5, metadata_filter=q09_filter)
    assert len(hits) >= 1
    assert all(h.chunk.document_type == "statutory_extract" for h in hits)
    assert any(h.chunk.document_id == "statute-contract-extract" for h in hits)

    # Date filter <= 2005-12-31 must exclude post-2005 judgments AND null-date statutes
    date_filter = MetadataFilter(court="Supreme Court of India", decision_date_to="2005-12-31")
    d_hits = bm25.search("arbitration penalty contract", top_k=10, metadata_filter=date_filter)
    assert all(h.chunk.decision_date is not None and h.chunk.decision_date <= "2005-12-31" for h in d_hits)


def test_client_isolation_blocks_private_evidence_in_public_search() -> None:
    pub_meta = {"matter_id": None, "scope": "public_corpus", "court": "Supreme Court of India", "document_type": "judgment"}
    priv_a = {"matter_id": "matter-a", "scope": "private_matter-a", "court": None, "document_type": "private_matter_pdf"}
    priv_b = {"matter_id": "matter-b", "scope": "private_matter-b", "court": None, "document_type": "private_matter_pdf"}

    pub_filter = MetadataFilter(scope="public_corpus")
    assert pub_filter.matches(pub_meta) is True
    assert pub_filter.matches(priv_a) is False
    assert pub_filter.matches(priv_b) is False


def test_hybrid_rrf_ranking_and_overlap_dedup() -> None:
    docs, _ = load_full_corpus(strict_verify=True)
    ch = chunk_document(docs[0], target_words=100, max_words=140, overlap_words=0)
    assert len(ch) >= 2
    bm25_hits = [
        RetrievalHit(rank=1, score=5.0, chunk=ch[0], method="bm25", bm25_rank=1, bm25_score=5.0),
        RetrievalHit(rank=2, score=3.0, chunk=ch[1], method="bm25", bm25_rank=2, bm25_score=3.0),
    ]
    dense_hits = [
        RetrievalHit(rank=1, score=0.9, chunk=ch[1], method="dense", dense_rank=1, dense_score=0.9),
        RetrievalHit(rank=2, score=0.7, chunk=ch[0], method="dense", dense_rank=2, dense_score=0.7),
    ]
    # Use a dummy HybridRetriever object for pure fuse() logic
    hyb = HybridRetriever(bm25=None, dense=None, rrf_k=60, dedup_overlap_ratio=0.65)  # type: ignore[arg-type]
    fused = hyb.fuse(bm25_hits, dense_hits, top_k=5)
    assert len(fused) == 2
    for h in fused:
        assert h.bm25_rank is not None and h.dense_rank is not None
        assert abs(h.score - (1 / 61 + 1 / 62)) < 1e-12

    # Identical overlapping chunk should be deduplicated
    dup_hit = RetrievalHit(rank=1, score=9.0, chunk=ch[0], method="bm25", bm25_rank=1, bm25_score=9.0)
    fused_dup = hyb.fuse([dup_hit, bm25_hits[0]], [], top_k=5)
    assert len(fused_dup) == 1


def test_missing_embedding_model_raises_explicit_error() -> None:
    docs, _ = load_full_corpus(strict_verify=True)
    small_chunks = chunk_document(docs[0])[:1]
    with pytest.raises(DenseModelUnavailableError):
        DenseRetriever.build_index(
            small_chunks,
            model_name="nonexistent-org/definitely-missing-vaidh-model-xyz",
            local_files_only=True,
        )


def test_evidence_answer_provenance_and_abstention() -> None:
    docs, _ = load_full_corpus(strict_verify=True)
    contract = next(d for d in docs if d.document_id == "statute-contract-extract")
    chunks = chunk_document(contract, target_words=220, max_words=300, overlap_words=45)
    hits = [RetrievalHit(rank=i + 1, score=1.0, chunk=c, method="bm25") for i, c in enumerate(chunks[:3])]

    ans = build_evidence_answer("Section 74 penalty reasonable compensation breach", hits)
    assert ans["status"] in ("grounded_extract", "partial_evidence")
    assert len(ans["statements"]) >= 1
    for st in ans["statements"]:
        assert st["document_id"] == "statute-contract-extract"
        assert contract.text[st["offset_start"] : st["offset_end"]] == st["quote"]
        assert st["relevance_explanation"]

    # Out-of-scope query must abstain honestly
    oos = build_evidence_answer("solar power depreciation Mars taxation Antarctica", hits)
    assert oos["status"] == "insufficient_evidence"
    assert oos["statements"] == []


def test_persisted_stage03_indexes_and_metrics_artifacts() -> None:
    integrity_path = STAGE03_DIR / "corpus_integrity.json"
    metrics_path = STAGE03_DIR / "retrieval_metrics.json"
    dense_dir = STAGE03_DIR / "dense_index"
    pools_path = STAGE03_DIR / "hybrid_candidate_pools_q01_q10.jsonl"

    assert integrity_path.is_file()
    assert metrics_path.is_file()
    assert (dense_dir / "faiss.index").is_file()
    assert (dense_dir / "vector_metadata.json").is_file()
    assert (STAGE03_DIR / "bm25_index.pkl").is_file()
    assert pools_path.is_file()

    chunks = _load_persisted_chunks()
    assert len(chunks) > 3000
    assert len({c.document_id for c in chunks}) == 244

    # Verify FAISS index vector count & metadata alignment without re-downloading model
    dense = DenseRetriever.load(dense_dir, chunks, load_model=False)
    assert dense.index.ntotal == len(chunks)
    assert dense.dimension == 384
    assert dense.model_name == DENSE_EMBEDDING_MODEL
    assert len(dense.vector_meta) == len(chunks)
    assert dense.vector_meta[0]["vector_id"] == 0
    assert dense.vector_meta[-1]["vector_id"] == len(chunks) - 1
    assert dense.vector_meta[0]["chunk_id"] == chunks[0].chunk_id

    # Verify BM25 reload & search works
    bm25 = BM25Retriever.load(STAGE03_DIR / "bm25_index.pkl", chunks)
    res = bm25.search("Section 74 penalty compensation", top_k=3)
    assert len(res) == 3

    # Verify Q01-Q10 metrics & frozen 20-candidate pools
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert metrics["coverage"]["corpus_records_indexed"] == 244
    assert metrics["coverage"]["corpus_words_indexed"] == 1_000_000
    assert len(metrics["per_question"]) == 10
    for method in ("bm25", "dense", "hybrid_rrf"):
        agg = metrics["aggregate_metrics"][method]
        for mk in ("doc_recall_at_5", "doc_mrr_at_5", "passage_recall_at_5", "passage_mrr_at_5"):
            assert 0.0 <= agg[mk] <= 1.0

    pools = [json.loads(ln) for ln in pools_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(pools) == 10
    for p in pools:
        assert 1 <= p["candidate_count"] <= 20
        assert len(p["candidates"]) == p["candidate_count"]


def test_q10_derivation_and_scoring_math() -> None:
    q10 = derive_q10_question_from_petition()
    assert q10["source_document_id"] == "matter-a-petition"
    assert "no-dues certificate" in q10["derived_question"].lower()

    # Exact scoring sanity check (doc + passage overlap)
    ch = RetrievalChunk(
        chunk_id="c1",
        document_id="d1",
        case_family_id="f1",
        document_type="judgment",
        title="Test",
        court="Supreme Court of India",
        decision_date="2000-01-01",
        year=2000,
        split="public_eval",
        scope="public_corpus",
        matter_id=None,
        chunk_index=0,
        offset_start=0,
        offset_end=100,
        text="x" * 100,
        word_count=1,
        doc_text_sha256="sha1",
        page_numbers=(),
    )
    hit = RetrievalHit(rank=1, score=1.0, chunk=ch, method="bm25")
    refs = [{"document_id": "d1", "text_sha256": "sha1", "offset_start": 50, "offset_end": 150}]
    sc = score_hits_against_references([hit], refs, k=5, overlap_threshold=0.30)
    assert sc["doc_recall_at_5"] == 1.0
    assert sc["doc_mrr_at_5"] == 1.0
    assert sc["passage_recall_at_5"] == 1.0  # 50/100 = 0.50 >= 0.30
    assert sc["passage_mrr_at_5"] == 1.0
