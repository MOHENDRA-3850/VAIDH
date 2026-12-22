"""Official Q01-Q10 retrieval evaluator (BM25 vs Dense vs Hybrid RRF).

Fixed evaluation rules (declared BEFORE comparison):
- Official queries loaded verbatim from `data/evaluation/retrieval_queries.jsonl`.
- Official reference passages loaded from `data/evaluation/retrieval_reference_passages.jsonl`
  (never injected into retrieval pools!).
- Document-level Recall@5 & MRR@5: match `document_id`, deduplicate before top-5.
- Passage-level Recall@5 & MRR@5: require identical `document_id` AND `doc_text_sha256`
  AND overlap >= `PASSAGE_OVERLAP_THRESHOLD` (0.30) of the reference span length.
  Each reference passage is counted at most once.
- Q10 petition-derived query is derived dynamically from `matter-a/petition.pdf`
  once and held FIXED across BM25, Dense, and Hybrid.
- Zero tuning on `public_eval` labels.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from configs.settings import PASSAGE_OVERLAP_THRESHOLD, RERANKER_CANDIDATE_POOL_SIZE, RETRIEVAL_TOP_K
from vaidh.ingestion.pdf_processor import extract_pdf_pages
from vaidh.retrieval.bm25_retriever import BM25Retriever, RetrievalHit
from vaidh.retrieval.dense_retriever import DenseRetriever
from vaidh.retrieval.filters import filter_from_query_record
from vaidh.retrieval.hybrid_retriever import HybridRetriever
from vaidh.utils.metrics import mrr_at_k, recall_at_k
from vaidh.utils.paths import read_text_exact, resolve_data_path


def derive_q10_question_from_petition() -> dict[str, Any]:
    """Dynamically read Client A's petition.pdf and derive the fixed Q10 legal query."""
    pet_path = resolve_data_path("data/matters/matter-a/petition.pdf")
    page = extract_pdf_pages(
        pet_path,
        document_id="matter-a-petition",
        version="v1",
        language="en",
        pages=[1],
    )[0]
    text = page.native_text
    # Normalize ligatures ONLY on a matching copy so source text stays exact
    match_text = text.replace("\ufb01", "fi").replace("\ufb02", "fl")
    req_match = re.search(r"requests research on\s+([^.]+\.)", match_text, re.IGNORECASE)
    if req_match:
        issue = " ".join(req_match.group(1).split())
        derived_q = (
            f"Under Indian law, {issue} "
            "Include material supporting and limiting further claims after a disputed full-and-final settlement."
        )
    else:
        derived_q = "Can a party claim unpaid amounts after disputing a no-dues certificate?"
    return {
        "source_document_id": "matter-a-petition",
        "source_path": "data/matters/matter-a/petition.pdf",
        "source_page": 1,
        "extracted_issue": req_match.group(1) if req_match else None,
        "derived_question": derived_q,
    }


def _passage_overlap_fraction(
    hit: RetrievalHit,
    ref: dict[str, Any],
) -> float:
    c = hit.chunk
    if c.document_id != ref["document_id"]:
        return 0.0
    if ref.get("text_sha256") and c.doc_text_sha256 != ref["text_sha256"]:
        return 0.0
    rs, re_ = int(ref["offset_start"]), int(ref["offset_end"])
    inter = max(0, min(c.offset_end, re_) - max(c.offset_start, rs))
    ref_len = max(re_ - rs, 1)
    return inter / ref_len


def score_hits_against_references(
    hits: list[RetrievalHit],
    references: list[dict[str, Any]],
    *,
    k: int = RETRIEVAL_TOP_K,
    overlap_threshold: float = PASSAGE_OVERLAP_THRESHOLD,
) -> dict[str, Any]:
    """Compute document-level and passage-level Recall@K & MRR@K cleanly."""
    # Document-level (deduplicated top-K)
    ranked_doc_ids = [h.chunk.document_id for h in hits]
    gold_doc_ids = {r["document_id"] for r in references}
    doc_recall = recall_at_k(ranked_doc_ids, gold_doc_ids, k=k)
    doc_mrr = mrr_at_k(ranked_doc_ids, gold_doc_ids, k=k)

    # Passage-level (each reference counted at most once)
    top_hits = hits[:k]
    matched_refs: set[int] = set()
    first_hit_rank: int | None = None
    for rank, h in enumerate(top_hits, start=1):
        for r_idx, ref in enumerate(references):
            if r_idx in matched_refs:
                continue
            if _passage_overlap_fraction(h, ref) >= overlap_threshold:
                matched_refs.add(r_idx)
                if first_hit_rank is None:
                    first_hit_rank = rank
    pass_recall = len(matched_refs) / len(references) if references else 0.0
    pass_mrr = (1.0 / first_hit_rank) if first_hit_rank is not None else 0.0

    return {
        "doc_recall_at_5": doc_recall,
        "doc_mrr_at_5": doc_mrr,
        "passage_recall_at_5": pass_recall,
        "passage_mrr_at_5": pass_mrr,
        "passage_hits": len(matched_refs),
        "passage_total_refs": len(references),
        "first_doc_hit_rank": next(
            (idx for idx, did in enumerate(_dedup(ranked_doc_ids)[:k], start=1) if did in gold_doc_ids),
            None,
        ),
        "first_passage_hit_rank": first_hit_rank,
    }


def _dedup(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _summarize_hit(hit: RetrievalHit) -> dict[str, Any]:
    c = hit.chunk
    return {
        "rank": hit.rank,
        "score": round(hit.score, 6),
        "chunk_id": c.chunk_id,
        "document_id": c.document_id,
        "title": c.title,
        "document_type": c.document_type,
        "court": c.court,
        "decision_date": c.decision_date,
        "offset_start": c.offset_start,
        "offset_end": c.offset_end,
        "page_numbers": list(c.page_numbers),
        "bm25_rank": hit.bm25_rank,
        "bm25_score": round(hit.bm25_score, 6) if hit.bm25_score is not None else None,
        "dense_rank": hit.dense_rank,
        "dense_score": round(hit.dense_score, 6) if hit.dense_score is not None else None,
    }


def evaluate_q01_q10(
    *,
    bm25: BM25Retriever,
    dense: DenseRetriever,
    hybrid: HybridRetriever,
    top_k: int = RETRIEVAL_TOP_K,
    candidate_pool_size: int = RERANKER_CANDIDATE_POOL_SIZE,
    local_files_only: bool = True,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Evaluate BM25, Dense, and Hybrid on official Q01-Q10 and export frozen 20-pools."""
    queries = [
        json.loads(ln)
        for ln in read_text_exact(resolve_data_path("data/evaluation/retrieval_queries.jsonl")).splitlines()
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
    q10_derived = derive_q10_question_from_petition()

    per_query: list[dict[str, Any]] = []
    frozen_pools: list[dict[str, Any]] = []
    agg: dict[str, dict[str, list[float]]] = {
        m: {
            "doc_recall_at_5": [],
            "doc_mrr_at_5": [],
            "passage_recall_at_5": [],
            "passage_mrr_at_5": [],
        }
        for m in ("bm25", "dense", "hybrid_rrf")
    }

    for q in queries:
        qid = q["query_id"]
        # Use official wording verbatim; for Q10 use the fixed petition-derived query
        query_text = q10_derived["derived_question"] if qid == "Q10" else q["question"]
        meta_filter = filter_from_query_record(q)
        refs = refs_by_qid[qid]

        bm25_hits = bm25.search(query_text, top_k=candidate_pool_size, metadata_filter=meta_filter)
        dense_hits = dense.search(
            query_text,
            top_k=candidate_pool_size,
            metadata_filter=meta_filter,
            local_files_only=local_files_only,
        )
        hybrid_hits = hybrid.search(
            query_text,
            top_k=candidate_pool_size,
            metadata_filter=meta_filter,
            local_files_only=local_files_only,
        )

        # Save frozen top-20 Hybrid candidate pool for Stage 05 reranking (never inject gold!)
        frozen_pools.append(
            {
                "query_id": qid,
                "query_text": query_text,
                "official_prompt": q["question"],
                "active_filters": meta_filter.explain_active(),
                "candidate_count": len(hybrid_hits),
                "candidates": [
                    {**_summarize_hit(h), "text": h.chunk.text}
                    for h in hybrid_hits[:candidate_pool_size]
                ],
            }
        )

        q_entry: dict[str, Any] = {
            "query_id": qid,
            "input_type": q["input_type"],
            "official_question": q["question"],
            "executed_query": query_text,
            "active_filters": meta_filter.explain_active(),
            "gold_document_ids": sorted({r["document_id"] for r in refs}),
            "gold_passage_count": len(refs),
            "methods": {},
        }
        for m_name, hits in (("bm25", bm25_hits), ("dense", dense_hits), ("hybrid_rrf", hybrid_hits)):
            sc = score_hits_against_references(hits, refs, k=top_k)
            for mk in ("doc_recall_at_5", "doc_mrr_at_5", "passage_recall_at_5", "passage_mrr_at_5"):
                agg[m_name][mk].append(float(sc[mk]))
            q_entry["methods"][m_name] = {
                "scores": sc,
                "top_5": [_summarize_hit(h) for h in hits[:top_k]],
            }
        per_query.append(q_entry)

    averages = {
        m_name: {
            mk: round(sum(vals) / len(vals), 4) if vals else 0.0
            for mk, vals in m_dict.items()
        }
        for m_name, m_dict in agg.items()
    }

    report: dict[str, Any] = {
        "evaluation_set": "data/evaluation/retrieval_queries.jsonl (Q01-Q10)",
        "reference_file": "data/evaluation/retrieval_reference_passages.jsonl",
        "matching_rules": {
            "document_level": "Exact document_id match; deduplicate ranked document_ids before taking top 5.",
            "passage_level": (
                f"Same document_id + doc_text_sha256 + overlap >= {PASSAGE_OVERLAP_THRESHOLD:.2f} "
                "of reference span length; each reference counted at most once."
            ),
            "top_k": top_k,
            "candidate_pool_size_saved": candidate_pool_size,
        },
        "q10_derivation": q10_derived,
        "notes_and_limitations": [
            "Known positive reference passages are NOT exhaustive; unlabelled relevant passages may exist.",
            "Stage 00 leakage finding (documented, NOT removed): train doc `sc-a2ed0c333c005b26` "
            "(M/S. Kailash Nath Associates vs Delhi Development Authority & Anr) mentions Fateh Chand, "
            "Maula Bux and Saw Pipes and quotes verbatim 120+ char prefixes matching Q02 and Q03 reference passages. "
            "No retrieval weights were trained or tuned on public_eval labels in Stage 03.",
            "public_eval family `family-0c1ed13a09bc2452` contains two Maula Bux records "
            "(`sc-26aa2adfaf277f30` and `sc-7e4e483983b04ca5`); only `sc-7e4e483983b04ca5` is listed in Q02 refs.",
        ],
        "aggregate_metrics": averages,
        "per_question": per_query,
    }
    return report, frozen_pools
