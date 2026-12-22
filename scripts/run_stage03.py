"""Stage 03 full-corpus retrieval pipeline runner.

Executes:
1. Full 244-doc / 1,000,000-word corpus load + integrity verification.
2. Deterministic retrieval-oriented chunking (exact offsets, no recleaning).
3. Full BM25 sparse index build & persistence.
4. Full Dense index build using `BAAI/bge-small-en-v1.5` (CPU, batch_size=8) & FAISS persistence.
5. Hybrid RRF (k=60) retriever setup.
6. Official Q01-Q10 evaluation (BM25 vs Dense vs Hybrid) + frozen top-20 Hybrid pools.
7. Sample evidence-grounded answers (Q01, Q09, Q10, and an out-of-scope abstention test).

Note: Never modifies original assignment files. Never silently substitutes embedding model.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

# Windows OpenMP guard & import faiss BEFORE torch/sentence_transformers
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402, F401

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR, DENSE_EMBEDDING_MODEL, set_global_seed
from vaidh.evaluation.retrieval_evaluator import evaluate_q01_q10
from vaidh.retrieval.bm25_retriever import BM25Retriever
from vaidh.retrieval.corpus_loader import load_full_corpus
from vaidh.retrieval.dense_retriever import (
    DenseModelUnavailableError,
    DenseRetriever,
    current_rss_mib,
)
from vaidh.retrieval.evidence_answer import build_evidence_answer
from vaidh.retrieval.filters import MetadataFilter
from vaidh.retrieval.hybrid_retriever import HybridRetriever
from vaidh.retrieval.retrieval_chunker import chunk_corpus
from vaidh.utils.logging_config import configure_logging
from vaidh.utils.paths import ensure_output_dir

STAGE03_DIR = ARTIFACTS_DIR / "stage03"


def run_stage03(
    *,
    out_dir: Path = STAGE03_DIR,
    target_words: int = 220,
    max_words: int = 300,
    overlap_words: int = 45,
    batch_size: int = 8,
    rrf_k: int = 60,
    local_files_only: bool = False,
) -> dict[str, Any]:
    set_global_seed(42)
    logger = configure_logging("stage03")
    ensure_output_dir(out_dir)

    t0 = time.perf_counter()
    logger.info("Stage 03 started: loading full 244-doc / 1,000,000-word clean corpus...")

    # 1. Load & verify full corpus
    documents, integrity = load_full_corpus(strict_verify=True)
    (out_dir / "corpus_integrity.json").write_text(
        json.dumps(integrity, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info(
        f"Corpus verified: {integrity['record_count']} records, "
        f"{integrity['total_words']} words, types={integrity['counts_by_type']}."
    )

    # 2. Retrieval-oriented chunking
    t_chunk = time.perf_counter()
    chunks, chunk_stats = chunk_corpus(
        documents,
        target_words=target_words,
        max_words=max_words,
        overlap_words=overlap_words,
    )
    chunk_stats["elapsed_sec"] = round(time.perf_counter() - t_chunk, 2)
    # Persist chunks metadata & text cleanly for fast reload
    chunks_path = out_dir / "retrieval_chunks.jsonl"
    with chunks_path.open("w", encoding="utf-8") as fh:
        for c in chunks:
            row = c.to_metadata()
            row["text"] = c.text
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    (out_dir / "chunking_stats.json").write_text(
        json.dumps(chunk_stats, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info(
        f"Chunking done in {chunk_stats['elapsed_sec']}s: "
        f"{chunk_stats['total_chunks']} chunks covering {chunk_stats['unique_documents_covered']} docs."
    )

    # 3. Full BM25 index
    t_bm25 = time.perf_counter()
    bm25 = BM25Retriever(chunks)
    bm25_path = bm25.save(out_dir / "bm25_index.pkl")
    bm25_sec = round(time.perf_counter() - t_bm25, 2)
    logger.info(f"BM25 index built & saved to {bm25_path.name} in {bm25_sec}s (RAM={current_rss_mib():.1f} MiB).")

    # 4. Full Dense index (BAAI/bge-small-en-v1.5, CPU, conservative batch_size=8)
    t_dense = time.perf_counter()
    def _log_progress(done: int, total: int, rss_mib: float) -> None:
        logger.info(f"Dense embedding progress: {done}/{total} chunks ({100*done/total:.1f}%) | RSS={rss_mib:.1f} MiB")

    try:
        dense = DenseRetriever.build_index(
            chunks,
            model_name=DENSE_EMBEDDING_MODEL,
            batch_size=batch_size,
            local_files_only=local_files_only,
            progress_callback=_log_progress,
        )
    except DenseModelUnavailableError as exc:
        logger.error(f"BLOCKED: {exc}")
        blocker_report = {
            "status": "BLOCKED",
            "reason": str(exc),
            "corpus_integrity": integrity,
            "chunking_stats": chunk_stats,
            "bm25_index_saved": str(bm25_path),
        }
        (out_dir / "stage03_blocker.json").write_text(
            json.dumps(blocker_report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        raise

    dense_paths = dense.save(out_dir / "dense_index")
    dense_sec = round(time.perf_counter() - t_dense, 2)
    dense.build_stats["elapsed_sec"] = dense_sec
    (out_dir / "dense_index" / "dense_build_stats.json").write_text(
        json.dumps(dense.build_stats, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info(
        f"Dense index built in {dense_sec}s: {dense.build_stats['vectors_indexed']} vectors "
        f"(dim={dense.build_stats['dimension']}), peak RAM={dense.build_stats['ram_peak_mib']} MiB."
    )

    # 5. Hybrid RRF retriever
    hybrid = HybridRetriever(bm25, dense, rrf_k=rrf_k, candidate_pool=100, dedup_overlap_ratio=0.65)

    # 6. Official Q01-Q10 Evaluation
    logger.info("Running official Q01-Q10 evaluation (BM25 vs Dense vs Hybrid RRF)...")
    eval_report, frozen_pools = evaluate_q01_q10(
        bm25=bm25,
        dense=dense,
        hybrid=hybrid,
        top_k=5,
        candidate_pool_size=20,
        local_files_only=True,
    )
    eval_report["coverage"] = {
        "corpus_records_indexed": integrity["record_count"],
        "corpus_words_indexed": integrity["total_words"],
        "retrieval_chunks_indexed": chunk_stats["total_chunks"],
        "bm25_coverage_records": integrity["record_count"],
        "dense_vectors_indexed": dense.build_stats["vectors_indexed"],
        "dense_embedding_model": DENSE_EMBEDDING_MODEL,
        "dense_embedding_dim": dense.build_stats["dimension"],
        "hybrid_reuses_both_full_indexes": True,
    }
    eval_report["build_telemetry"] = {
        "chunking_sec": chunk_stats["elapsed_sec"],
        "bm25_build_sec": bm25_sec,
        "dense_build_stats": dense.build_stats,
        "rrf_k": rrf_k,
        "total_elapsed_sec": round(time.perf_counter() - t0, 2),
    }

    (out_dir / "retrieval_metrics.json").write_text(
        json.dumps(eval_report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    pools_path = out_dir / "hybrid_candidate_pools_q01_q10.jsonl"
    with pools_path.open("w", encoding="utf-8") as fh:
        for row in frozen_pools:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    # 7. Save sample grounded answers (Q01, Q09, Q10 + abstention probe)
    sample_answers: dict[str, Any] = {}
    for q_row in eval_report["per_question"]:
        if q_row["query_id"] in ("Q01", "Q09", "Q10"):
            mf = MetadataFilter(
                court=q_row["active_filters"].get("court"),
                document_type=q_row["active_filters"].get("document_type"),
                decision_date_to=q_row["active_filters"].get("decision_date_to"),
                scope=q_row["active_filters"].get("scope", "public_corpus"),
            )
            top_hits = hybrid.search(q_row["executed_query"], top_k=5, metadata_filter=mf, local_files_only=True)
            sample_answers[q_row["query_id"]] = build_evidence_answer(q_row["executed_query"], top_hits)

    oos_query = "What are the tax depreciation rates for solar power plants in Antarctica under Mars law?"
    oos_hits = hybrid.search(oos_query, top_k=5, local_files_only=True)
    sample_answers["OUT_OF_SCOPE_TEST"] = build_evidence_answer(oos_query, oos_hits)

    (out_dir / "sample_evidence_answers.json").write_text(
        json.dumps(sample_answers, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    dense.release_model()
    logger.info(
        f"Stage 03 COMPLETE in {eval_report['build_telemetry']['total_elapsed_sec']}s! "
        f"Metrics: {json.dumps(eval_report['aggregate_metrics'])}"
    )
    return eval_report


if __name__ == "__main__":
    report = run_stage03()
    print("\n=== STAGE 03 AGGREGATE METRICS (Q01-Q10) ===")
    print(json.dumps(report["aggregate_metrics"], indent=2))
    print("\n=== COVERAGE & TELEMETRY ===")
    print(json.dumps(report["coverage"], indent=2))
    print(json.dumps(report["build_telemetry"], indent=2))
