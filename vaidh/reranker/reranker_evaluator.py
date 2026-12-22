"""Public Q01-Q10 evaluator comparing Hybrid baseline vs frozen rerankers on identical 20-pools.

Strictly never inserts missing gold passages into candidate pools.
Reports:
- Strict top-5 chunk document Recall@5 & MRR@5 (matches PDF p.10 deduplicated top-5)
- Top-20 deduplicated-doc Recall@5 & MRR@5 (matching Stage 03 comparison convention)
- Passage-level Recall@5 & MRR@5 (declared >= 0.30 reference-span overlap rule)
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from configs.settings import PASSAGE_OVERLAP_THRESHOLD, RETRIEVAL_TOP_K
from vaidh.reranker.cross_encoder_reranker import load_cross_encoder, score_pairs
from vaidh.utils.metrics import mrr_at_k, recall_at_k
from vaidh.utils.paths import read_text_exact, resolve_data_path


def _passage_overlap_fraction(cand: dict[str, Any], ref: dict[str, Any]) -> float:
    if cand["document_id"] != ref["document_id"]:
        return 0.0
    rs, re_ = int(ref["offset_start"]), int(ref["offset_end"])
    inter = max(0, min(int(cand["offset_end"]), re_) - max(int(cand["offset_start"]), rs))
    return inter / max(re_ - rs, 1)


def score_candidate_list(
    candidates: list[dict[str, Any]],
    refs: list[dict[str, Any]],
    *,
    k: int = RETRIEVAL_TOP_K,
    overlap_threshold: float = PASSAGE_OVERLAP_THRESHOLD,
) -> dict[str, Any]:
    """Compute exact doc-level (both strict-top5 and dedup-pool) + passage-level @5."""
    gold_docs = {r["document_id"] for r in refs}

    # Strict top-5 chunks' doc IDs
    strict_top5_docs = [c["document_id"] for c in candidates[:k]]
    strict_doc_recall = recall_at_k(strict_top5_docs, gold_docs, k=k)
    strict_doc_mrr = mrr_at_k(strict_top5_docs, gold_docs, k=k)

    # Dedup across full 20-pool then take first 5 distinct docs (Stage 03 convention)
    all_docs = [c["document_id"] for c in candidates]
    dedup_doc_recall = recall_at_k(all_docs, gold_docs, k=k)
    dedup_doc_mrr = mrr_at_k(all_docs, gold_docs, k=k)

    # Passage-level @5 (each reference counted once)
    matched: set[int] = set()
    first_pass_rank: int | None = None
    for rank, c in enumerate(candidates[:k], start=1):
        for r_idx, ref in enumerate(refs):
            if r_idx in matched:
                continue
            if _passage_overlap_fraction(c, ref) >= overlap_threshold:
                matched.add(r_idx)
                if first_pass_rank is None:
                    first_pass_rank = rank
    pass_recall = len(matched) / len(refs) if refs else 0.0
    pass_mrr = (1.0 / first_pass_rank) if first_pass_rank is not None else 0.0

    return {
        "strict_doc_recall_at_5": strict_doc_recall,
        "strict_doc_mrr_at_5": strict_doc_mrr,
        "dedup_doc_recall_at_5": dedup_doc_recall,
        "dedup_doc_mrr_at_5": dedup_doc_mrr,
        "passage_recall_at_5": pass_recall,
        "passage_mrr_at_5": pass_mrr,
        "first_passage_hit_rank": first_pass_rank,
    }


def evaluate_models_on_frozen_pools(
    *,
    pools_path: Path,
    model_specs: list[tuple[str, str | Path]],  # [(label, model_name_or_ckpt_dir), ...]
    local_files_only: bool = True,
) -> dict[str, Any]:
    """Score identical frozen Stage 03 Hybrid candidate pools with baseline + each model."""
    pools = [
        json.loads(ln)
        for ln in pools_path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    refs_by_qid = {
        row["query_id"]: row["relevant_passages"]
        for row in (
            json.loads(ln)
            for ln in read_text_exact(
                resolve_data_path("data/evaluation/retrieval_reference_passages.jsonl")
            ).splitlines()
            if ln.strip()
        )
    }

    # Score baseline Hybrid first (original order untouched)
    results_by_model: dict[str, dict[str, Any]] = {"hybrid_baseline": {}}
    timings_sec: dict[str, float] = {"hybrid_baseline": 0.0}
    for p in pools:
        qid = p["query_id"]
        cands = p["candidates"]
        results_by_model["hybrid_baseline"][qid] = {
            "scores": score_candidate_list(cands, refs_by_qid[qid]),
            "top_5_chunks": [
                {
                    "rank": i,
                    "chunk_id": c["chunk_id"],
                    "document_id": c["document_id"],
                    "score": c["score"],
                }
                for i, c in enumerate(cands[:5], start=1)
            ],
        }

    # Score each model on the EXACT SAME candidate IDs
    for label, model_ref in model_specs:
        t0 = time.perf_counter()
        tokenizer, model = load_cross_encoder(model_ref, local_files_only=local_files_only)
        results_by_model[label] = {}
        for p in pools:
            qid = p["query_id"]
            cands = p["candidates"]
            q_text = p["query_text"]
            ce_scores = score_pairs(
                model,
                tokenizer,
                [(q_text, c["text"]) for c in cands],
                batch_size=8,
                max_length=256,
            )
            reranked = sorted(
                zip(ce_scores, cands),
                key=lambda x: (-x[0], x[1]["rank"]),
            )
            ordered_cands = [c for _, c in reranked]
            results_by_model[label][qid] = {
                "scores": score_candidate_list(ordered_cands, refs_by_qid[qid]),
                "top_5_chunks": [
                    {
                        "rank": i,
                        "chunk_id": c["chunk_id"],
                        "document_id": c["document_id"],
                        "reranker_score": round(sc, 6),
                        "original_hybrid_rank": c["rank"],
                    }
                    for i, (sc, c) in enumerate(reranked[:5], start=1)
                ],
                "all_scores": [
                    {"chunk_id": c["chunk_id"], "document_id": c["document_id"], "reranker_score": round(sc, 6)}
                    for sc, c in reranked
                ],
            }
        timings_sec[label] = round(time.perf_counter() - t0, 2)

    # Aggregate 10-question means
    metric_keys = (
        "strict_doc_recall_at_5",
        "strict_doc_mrr_at_5",
        "dedup_doc_recall_at_5",
        "dedup_doc_mrr_at_5",
        "passage_recall_at_5",
        "passage_mrr_at_5",
    )
    aggregate: dict[str, dict[str, float]] = {}
    for label, qmap in results_by_model.items():
        aggregate[label] = {
            mk: round(sum(qmap[qid]["scores"][mk] for qid in qmap) / len(qmap), 4)
            for mk in metric_keys
        }

    return {
        "pool_file": str(pools_path),
        "pool_sizes": {p["query_id"]: p["candidate_count"] for p in pools},
        "overlap_threshold": PASSAGE_OVERLAP_THRESHOLD,
        "inference_time_sec": timings_sec,
        "aggregate_metrics": aggregate,
        "per_question": {
            p["query_id"]: {
                "query_text": p["query_text"],
                "gold_document_ids": sorted({r["document_id"] for r in refs_by_qid[p["query_id"]]}),
                "models": {label: results_by_model[label][p["query_id"]] for label in results_by_model},
            }
            for p in pools
        },
    }
