"""Stage 08 sequential performance benchmarks (zero retraining, zero artifact mutation).

Runs memory-heavy stages strictly one at a time on CPU, calling `gc.collect()`
between models to stay safely within host RAM (~2.5 GiB free headroom).
Measures cold-start vs warm-run latencies, mean/median/P95 (when n >= 5), and peak RSS MiB.
"""

from __future__ import annotations

import gc
import json
import os
import platform
import shutil
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402, F401  (Windows DLL load-order guard)

import numpy as np  # noqa: E402
import psutil  # noqa: E402
import torch  # noqa: E402

from vaidh.graphrag.graphrag_engine import GraphRAGEngine  # noqa: E402
from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph  # noqa: E402
from vaidh.legal_review.claim_checker import check_claim  # noqa: E402
from vaidh.meeting_analysis.classifier import load_contextual_classifier, predict_contextual  # noqa: E402
from vaidh.meeting_analysis.preprocessing import load_split_examples  # noqa: E402
from vaidh.reranker.cross_encoder_reranker import load_cross_encoder, score_pairs  # noqa: E402
from vaidh.retrieval.bm25_retriever import BM25Retriever  # noqa: E402
from vaidh.retrieval.corpus_loader import load_full_corpus  # noqa: E402
from vaidh.retrieval.dense_retriever import DenseRetriever  # noqa: E402
from vaidh.retrieval.filters import MetadataFilter, filter_from_query_record  # noqa: E402
from vaidh.retrieval.hybrid_retriever import HybridRetriever  # noqa: E402
from vaidh.retrieval.retrieval_chunker import RetrievalChunk  # noqa: E402
from vaidh.security.access_control import AccessGuard  # noqa: E402
from vaidh.storage.database import VaidhDatabase  # noqa: E402
from vaidh.utils.paths import read_text_exact, resolve_data_path  # noqa: E402

OUT_PATH = PROJECT_ROOT / "artifacts" / "stage08" / "performance_benchmarks.json"
STAGE03_DIR = PROJECT_ROOT / "artifacts" / "stage03"
STAGE04_DIR = PROJECT_ROOT / "artifacts" / "stage04"
STAGE05_MODEL = PROJECT_ROOT / "artifacts" / "stage05" / "v3_human_reviewed" / "models" / "config_a_pairwise_full49"
STAGE07_MODEL = PROJECT_ROOT / "artifacts" / "stage07" / "models" / "finetuned_contextual"
LIVE_DB = PROJECT_ROOT / "artifacts" / "vaidh.db"


def _rss_mib() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)


def _stats_ms(values_ms: list[float]) -> dict[str, Any]:
    s = sorted(values_ms)
    out: dict[str, Any] = {
        "n": len(s),
        "min_ms": round(s[0], 2),
        "max_ms": round(s[-1], 2),
        "mean_ms": round(statistics.mean(s), 2),
        "median_ms": round(statistics.median(s), 2),
        "p95_ms": round(float(np.percentile(s, 95)), 2) if len(s) >= 5 else None,
    }
    return out


def _load_chunks_jsonl(path: Path) -> list[RetrievalChunk]:
    chunks: list[RetrievalChunk] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        chunks.append(
            RetrievalChunk(
                chunk_id=r["chunk_id"],
                document_id=r["document_id"],
                case_family_id=r["case_family_id"],
                document_type=r["document_type"],
                title=r["title"],
                court=r.get("court"),
                decision_date=r.get("decision_date"),
                year=r.get("year"),
                split=r["split"],
                scope=r.get("scope", "public_corpus"),
                matter_id=r.get("matter_id"),
                chunk_index=int(r.get("chunk_index", 0)),
                offset_start=int(r["offset_start"]),
                offset_end=int(r["offset_end"]),
                text=r["text"],
                word_count=int(r["word_count"]),
                doc_text_sha256=r.get("doc_text_sha256") or r.get("text_sha256", ""),
                page_numbers=tuple(r.get("page_numbers") or ()),
            )
        )
    return chunks


def _load_q01_q10() -> list[dict[str, Any]]:
    q_path = resolve_data_path("data/evaluation/retrieval_queries.jsonl")
    rows = [json.loads(ln) for ln in read_text_exact(q_path).splitlines() if ln.strip()]
    # Use frozen Q10 query string from Stage 03 pools if present so all benchmarks match exactly
    pool_path = STAGE03_DIR / "hybrid_candidate_pools_q01_q10.jsonl"
    pool_q_map = {}
    for ln in pool_path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            pr = json.loads(ln)
            pool_q_map[pr["query_id"]] = pr["query_text"]
    for r in rows:
        qid = r.get("query_id") or r.get("id")
        r["query_id"] = qid
        if qid in pool_q_map:
            r["query"] = pool_q_map[qid]
        elif not r.get("query"):
            r["query"] = r.get("question", "")
    return rows


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    vm = psutil.virtual_memory()
    env_info = {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_logical_cores": psutil.cpu_count(logical=True),
        "cpu_physical_cores": psutil.cpu_count(logical=False),
        "total_ram_gib": round(vm.total / (1024**3), 2),
        "available_ram_start_gib": round(vm.available / (1024**3), 2),
        "python_version": platform.python_version(),
        "torch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "rss_start_mib": _rss_mib(),
    }

    benchmarks: dict[str, Any] = {}
    print("=== STAGE 08 SEQUENTIAL PERFORMANCE BENCHMARKS ===", flush=True)

    # 1. Full-corpus document loading (244 docs / 1M words)
    load_times: list[float] = []
    docs = []
    peak_rss = _rss_mib()
    for i in range(3):
        t0 = time.perf_counter()
        docs, report = load_full_corpus(strict_verify=True)
        load_times.append((time.perf_counter() - t0) * 1000.0)
        peak_rss = max(peak_rss, _rss_mib())
    doc_meta_by_id = {
        d.document_id: {
            "document_id": d.document_id,
            "case_family_id": d.case_family_id,
            "document_type": d.document_type,
            "title": d.title,
            "court": d.court,
            "decision_date": d.decision_date,
        }
        for d in docs
    }
    pub_docs_by_id = {d.document_id: d for d in docs}
    benchmarks["full_corpus_loading"] = {
        "docs_count": len(docs),
        "total_words": report["total_words"],
        "cold_ms": round(load_times[0], 2),
        "warm_stats": _stats_ms(load_times[1:]),
        "peak_rss_mib": peak_rss,
    }
    print(f"1. Full corpus load: cold={load_times[0]:.1f}ms, warm_med={statistics.median(load_times[1:]):.1f}ms, rss={peak_rss:.0f}MiB", flush=True)

    # 2. Retrieval chunk loading (6,219 chunks)
    chunk_times: list[float] = []
    chunks = []
    for _ in range(3):
        t0 = time.perf_counter()
        chunks = _load_chunks_jsonl(STAGE03_DIR / "retrieval_chunks.jsonl")
        chunk_times.append((time.perf_counter() - t0) * 1000.0)
        peak_rss = max(peak_rss, _rss_mib())
    benchmarks["chunk_jsonl_loading"] = {
        "chunks_count": len(chunks),
        "cold_ms": round(chunk_times[0], 2),
        "warm_stats": _stats_ms(chunk_times[1:]),
        "peak_rss_mib": peak_rss,
    }
    print(f"2. Chunk JSONL load ({len(chunks)}): cold={chunk_times[0]:.1f}ms, warm_med={statistics.median(chunk_times[1:]):.1f}ms", flush=True)

    queries = _load_q01_q10()

    # 3. BM25 search (persisted index load + cold & warm Q01-Q10)
    t0 = time.perf_counter()
    bm25 = BM25Retriever.load(STAGE03_DIR / "bm25_index.pkl", chunks)
    bm25_load_ms = (time.perf_counter() - t0) * 1000.0
    bm25_cold_q = []
    for q in queries:
        mf = filter_from_query_record(q)
        t0 = time.perf_counter()
        bm25.search(q["query"], top_k=20, metadata_filter=mf)
        bm25_cold_q.append((time.perf_counter() - t0) * 1000.0)
    bm25_warm_q = []
    for _ in range(3):
        for q in queries:
            mf = filter_from_query_record(q)
            t0 = time.perf_counter()
            bm25.search(q["query"], top_k=20, metadata_filter=mf)
            bm25_warm_q.append((time.perf_counter() - t0) * 1000.0)
    bm25_rss = _rss_mib()
    peak_rss = max(peak_rss, bm25_rss)
    benchmarks["bm25_search"] = {
        "index_load_cold_ms": round(bm25_load_ms, 2),
        "queries_evaluated": len(queries),
        "top_k": 20,
        "pass1_stats": _stats_ms(bm25_cold_q),
        "warm_stats": _stats_ms(bm25_warm_q),
        "rss_after_mib": bm25_rss,
    }
    print(f"3. BM25: load={bm25_load_ms:.1f}ms, warm_mean={statistics.mean(bm25_warm_q):.2f}ms, p95={np.percentile(bm25_warm_q, 95):.2f}ms", flush=True)

    # 4. Dense search (BAAI/bge-small-en-v1.5 + FAISS IndexFlatIP)
    t0 = time.perf_counter()
    dense = DenseRetriever.load(STAGE03_DIR / "dense_index", chunks, load_model=True, local_files_only=True)
    dense_load_ms = (time.perf_counter() - t0) * 1000.0
    dense_cold_q = []
    for q in queries:
        mf = filter_from_query_record(q)
        t0 = time.perf_counter()
        dense.search(q["query"], top_k=20, metadata_filter=mf, local_files_only=True)
        dense_cold_q.append((time.perf_counter() - t0) * 1000.0)
    dense_warm_q = []
    for _ in range(2):
        for q in queries:
            mf = filter_from_query_record(q)
            t0 = time.perf_counter()
            dense.search(q["query"], top_k=20, metadata_filter=mf, local_files_only=True)
            dense_warm_q.append((time.perf_counter() - t0) * 1000.0)
    dense_rss = _rss_mib()
    peak_rss = max(peak_rss, dense_rss)
    benchmarks["dense_search"] = {
        "model": dense.model_name,
        "vectors_indexed": int(dense.index.ntotal),
        "index_and_model_load_cold_ms": round(dense_load_ms, 2),
        "pass1_stats": _stats_ms(dense_cold_q),
        "warm_stats": _stats_ms(dense_warm_q),
        "rss_with_model_mib": dense_rss,
    }
    print(f"4. Dense: load={dense_load_ms:.1f}ms, warm_mean={statistics.mean(dense_warm_q):.2f}ms, p95={np.percentile(dense_warm_q, 95):.2f}ms, rss={dense_rss:.0f}MiB", flush=True)

    # 5. Hybrid RRF search (BM25 + Dense + RRF k=60)
    hybrid = HybridRetriever(bm25, dense, rrf_k=60)
    hyb_q = []
    for _ in range(2):
        for q in queries:
            mf = filter_from_query_record(q)
            t0 = time.perf_counter()
            hybrid.search(q["query"], top_k=20, metadata_filter=mf, local_files_only=True)
            hyb_q.append((time.perf_counter() - t0) * 1000.0)
    hyb_rss = _rss_mib()
    peak_rss = max(peak_rss, hyb_rss)
    benchmarks["hybrid_rrf_search"] = {
        "rrf_k": 60,
        "top_k": 20,
        "warm_stats": _stats_ms(hyb_q),
        "rss_after_mib": hyb_rss,
    }
    print(f"5. Hybrid RRF: mean={statistics.mean(hyb_q):.2f}ms, p95={np.percentile(hyb_q, 95):.2f}ms", flush=True)

    # 6. GraphRAG query latency on Q09 (while Hybrid is loaded; measure with graph ON)
    kg = LegalKnowledgeGraph.load(STAGE04_DIR)
    engine = GraphRAGEngine(hybrid, kg, doc_meta_by_id)
    q09 = next(q for q in queries if q["query_id"] == "Q09")
    q09_mf = filter_from_query_record(q09)
    t0 = time.perf_counter()
    engine.query(q09["query"], top_k=5, metadata_filter=q09_mf, enable_graph=True, local_files_only=True)
    grag_cold_ms = (time.perf_counter() - t0) * 1000.0
    grag_warm = []
    for _ in range(5):
        t0 = time.perf_counter()
        res_g = engine.query(q09["query"], top_k=5, metadata_filter=q09_mf, enable_graph=True, local_files_only=True)
        grag_warm.append((time.perf_counter() - t0) * 1000.0)
    grag_rss = _rss_mib()
    peak_rss = max(peak_rss, grag_rss)
    benchmarks["graphrag_q09_query"] = {
        "graph_nodes": kg.graph.number_of_nodes(),
        "graph_edges": kg.graph.number_of_edges(),
        "graph_status": res_g["graph_status"],
        "traversed_edges": res_g["graph_evidence"]["total_traversed_edges"],
        "cold_ms": round(grag_cold_ms, 2),
        "warm_stats": _stats_ms(grag_warm),
        "rss_after_mib": grag_rss,
    }
    print(f"6. GraphRAG Q09: cold={grag_cold_ms:.1f}ms, warm_mean={statistics.mean(grag_warm):.2f}ms", flush=True)

    # Release Dense/Hybrid BEFORE loading Reranker to keep RSS low!
    dense.release_model()
    del hybrid, engine, dense, bm25
    gc.collect()

    # 7. Reranker inference (frozen config_a_pairwise_full49 over 20-candidate pools for Q01-Q10)
    pool_rows = [json.loads(ln) for ln in (STAGE03_DIR / "hybrid_candidate_pools_q01_q10.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    t0 = time.perf_counter()
    ce_tok, ce_model = load_cross_encoder(STAGE05_MODEL, local_files_only=True)
    ce_load_ms = (time.perf_counter() - t0) * 1000.0
    rerank_q_ms = []
    for pr in pool_rows:
        pairs = [(pr["query_text"], c["text"]) for c in pr["candidates"]]
        t0 = time.perf_counter()
        score_pairs(ce_model, ce_tok, pairs, batch_size=8, max_length=256)
        rerank_q_ms.append((time.perf_counter() - t0) * 1000.0)
    ce_rss = _rss_mib()
    peak_rss = max(peak_rss, ce_rss)
    benchmarks["reranker_inference_20pool"] = {
        "model_path": "artifacts/stage05/v3_human_reviewed/models/config_a_pairwise_full49",
        "batch_size": 8,
        "max_length": 256,
        "model_load_cold_ms": round(ce_load_ms, 2),
        "per_query_stats": _stats_ms(rerank_q_ms),
        "total_10q_ms": round(sum(rerank_q_ms), 2),
        "rss_with_model_mib": ce_rss,
    }
    print(f"7. Reranker (20-pool x 10q): load={ce_load_ms:.1f}ms, mean/q={statistics.mean(rerank_q_ms):.1f}ms, p95/q={np.percentile(rerank_q_ms, 95):.1f}ms, rss={ce_rss:.0f}MiB", flush=True)

    del ce_model, ce_tok
    gc.collect()

    # 8. Legal claim verification latency (C01-C09 on isolated temp DB copy)
    claims_path = resolve_data_path("data/references/claim_checks.jsonl")
    claims = [json.loads(ln) for ln in read_text_exact(claims_path).splitlines() if ln.strip()]
    claim_suite_ms: list[float] = []
    with tempfile.TemporaryDirectory(prefix="vaidh_bench_") as td:
        tmp_db = Path(td) / "bench.db"
        shutil.copy2(LIVE_DB, tmp_db)
        db = VaidhDatabase(tmp_db)
        guard = AccessGuard(db)
        for _ in range(5):
            t0 = time.perf_counter()
            for cl in claims:
                check_claim(
                    claim_id=cl["claim_id"],
                    claim_text=cl["claim"],
                    matter_id=cl["matter_id"],
                    cited_evidence=cl["cited_evidence"],
                    db=db,
                    guard=guard,
                    public_corpus_docs=pub_docs_by_id,
                )
            claim_suite_ms.append((time.perf_counter() - t0) * 1000.0)
    benchmarks["legal_claim_verification_c01_c09"] = {
        "claims_per_suite": len(claims),
        "suite_stats_ms": _stats_ms(claim_suite_ms),
        "mean_per_claim_ms": round(statistics.mean(claim_suite_ms) / max(len(claims), 1), 2),
    }
    print(f"8. Claim check C01-C09 suite: mean={statistics.mean(claim_suite_ms):.2f}ms ({statistics.mean(claim_suite_ms)/len(claims):.2f}ms/claim)", flush=True)

    # 9. Meeting-role inference latency (fine-tuned Stage 07 ms-marco-MiniLM-L-6-v2)
    eval_examples = load_split_examples("public_eval")
    client_a_examples = [ex for ex in eval_examples if ex.meeting_id == "matter-a-meeting"]
    t0 = time.perf_counter()
    m_tok, m_model = load_contextual_classifier(STAGE07_MODEL, local_files_only=True)
    m_load_ms = (time.perf_counter() - t0) * 1000.0
    t0 = time.perf_counter()
    predict_contextual(m_model, m_tok, eval_examples, batch_size=32, max_length=96)
    pub_eval_ms = (time.perf_counter() - t0) * 1000.0
    client_a_ms: list[float] = []
    for _ in range(5):
        t0 = time.perf_counter()
        predict_contextual(m_model, m_tok, client_a_examples, batch_size=32, max_length=96)
        client_a_ms.append((time.perf_counter() - t0) * 1000.0)
    m_rss = _rss_mib()
    peak_rss = max(peak_rss, m_rss)
    benchmarks["meeting_role_inference"] = {
        "model_path": "artifacts/stage07/models/finetuned_contextual",
        "batch_size": 32,
        "max_length": 96,
        "model_load_cold_ms": round(m_load_ms, 2),
        "public_eval_337_spans_ms": round(pub_eval_ms, 2),
        "public_eval_ms_per_span": round(pub_eval_ms / max(len(eval_examples), 1), 2),
        "client_a_spans_count": len(client_a_examples),
        "client_a_stats_ms": _stats_ms(client_a_ms),
        "rss_with_model_mib": m_rss,
    }
    print(f"9. Meeting role inference: load={m_load_ms:.1f}ms, 337-span={pub_eval_ms:.1f}ms, clientA({len(client_a_examples)})={statistics.mean(client_a_ms):.1f}ms, rss={m_rss:.0f}MiB", flush=True)

    del m_model, m_tok
    gc.collect()

    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "environment": env_info,
        "overall_peak_rss_mib": peak_rss,
        "models_retrained": False,
        "protected_artifacts_modified": False,
        "benchmarks": benchmarks,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved benchmarks -> {OUT_PATH} (overall_peak_rss={peak_rss:.1f} MiB)", flush=True)


if __name__ == "__main__":
    main()
