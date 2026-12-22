"""Stage 04 runner: builds the 13-doc public legal knowledge graph, runs queries, Q09
GraphRAG traversal, Graph OFF vs ON comparison (Q01, Q02, Q09), and renders PNG visualization.

Strictly obeys:
- Public corpus only (zero Client A or Client B private docs).
- Does NOT modify Stage 03 metrics or frozen candidate pools.
- Does NOT modify original corpus or evaluation files.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

# Windows DLL guard: import faiss FIRST before torch / sentence_transformers
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402, F401

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR, set_global_seed
from vaidh.graphrag.corpus_selector import GRAPH_EVAL_QUERY_IDS, select_graph_corpus
from vaidh.graphrag.entity_extractor import extract_graph_entities
from vaidh.graphrag.graph_queries import (
    cases_citing_case,
    cases_connected_via_section,
    cases_discussing_statute,
    cases_for_issue,
    find_paths_with_evidence,
    relationships_between_cases,
)
from vaidh.graphrag.graph_visualizer import render_graph_png
from vaidh.graphrag.graphrag_engine import GraphRAGEngine
from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph
from vaidh.graphrag.relationship_extractor import extract_graph_relationships
from vaidh.retrieval.bm25_retriever import BM25Retriever
from vaidh.retrieval.corpus_loader import load_full_corpus
from vaidh.retrieval.dense_retriever import DenseRetriever
from vaidh.retrieval.filters import filter_from_query_record
from vaidh.retrieval.hybrid_retriever import HybridRetriever
from vaidh.retrieval.retrieval_chunker import RetrievalChunk
from vaidh.utils.logging_config import configure_logging
from vaidh.utils.paths import ensure_output_dir, read_text_exact, resolve_data_path

STAGE03_DIR = ARTIFACTS_DIR / "stage03"
STAGE04_DIR = ARTIFACTS_DIR / "stage04"


def _load_stage03_chunks() -> list[RetrievalChunk]:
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


def run_stage04(out_dir: Path = STAGE04_DIR) -> dict[str, Any]:
    set_global_seed(42)
    logger = configure_logging("stage04")
    ensure_output_dir(out_dir)
    t0 = time.perf_counter()

    # 1. Select 13 public legal records
    all_docs, _ = load_full_corpus(strict_verify=True)
    selected_docs, selection_report = select_graph_corpus(all_docs)
    (out_dir / "graph_corpus_selection.json").write_text(
        json.dumps(selection_report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info(
        f"Selected {selection_report['selected_count']} public records "
        f"({selection_report['judgment_count']} judgments, "
        f"{selection_report['statutory_extract_count']} statutes)."
    )

    # 2. Extract entities & relationships
    entities = extract_graph_entities(selected_docs)
    relationships, rejected = extract_graph_relationships(selected_docs, entities)

    (out_dir / "graph_entities.json").write_text(
        json.dumps([entities[k].to_dict() for k in sorted(entities)], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (out_dir / "graph_relationships.json").write_text(
        json.dumps(
            {
                "verified_relationships": [r.to_dict() for r in relationships],
                "rejected_or_ambiguous_candidates": rejected,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 3. Build & persist NetworkX MultiDiGraph
    kg = LegalKnowledgeGraph.build(entities, relationships)
    kg_paths = kg.save(out_dir)
    stats = kg.statistics()
    stats["rejected_or_ambiguous_count"] = len(rejected)
    stats["selected_public_documents"] = selection_report["selected_count"]
    (out_dir / "graph_statistics.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info(
        f"Graph built: {stats['num_nodes']} nodes, {stats['num_edges']} edges, "
        f"{stats['unique_entity_types']} entity types, {stats['unique_relationship_types']} rel types, "
        f"{stats['rejected_or_ambiguous_count']} rejected candidates."
    )

    # 4. Render visualization
    png_path = render_graph_png(kg, out_dir / "legal_knowledge_graph.png")
    logger.info(f"Visualization saved: {png_path}")

    # 5. Run representative legal graph queries
    sample_queries = {
        "cases_citing_fateh_chand": cases_citing_case(kg, "case:sc-796c056cd27c4167"),
        "cases_discussing_contract_act": cases_discussing_statute(kg, "statute:contract-act-1872"),
        "cases_for_no_dues_issue": cases_for_issue(kg, "issue:no-dues-full-settlement"),
        "relationships_ongc_and_fateh_chand": relationships_between_cases(
            kg, "case:sc-2438a5933b0f5db1", "case:sc-796c056cd27c4167"
        ),
        "cases_connected_via_section_74": cases_connected_via_section(kg, "section:ICA-1872-S74"),
        "paths_ongc_to_contract_act_extract": find_paths_with_evidence(
            kg, "case:sc-2438a5933b0f5db1", "statute:contract-act-1872", max_hops=3
        ),
    }
    (out_dir / "sample_graph_queries.json").write_text(
        json.dumps(sample_queries, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 6. Integrate with existing Stage 03 HybridRetriever (read-only!) & run Q01, Q02, Q09
    chunks = _load_stage03_chunks()
    bm25 = BM25Retriever.load(STAGE03_DIR / "bm25_index.pkl", chunks)
    dense = DenseRetriever.load(STAGE03_DIR / "dense_index", chunks, load_model=True, local_files_only=True)
    hybrid = HybridRetriever(bm25, dense, rrf_k=60, candidate_pool=100, dedup_overlap_ratio=0.65)
    doc_meta_by_id = {
        d.document_id: {
            "document_id": d.document_id,
            "case_family_id": d.case_family_id,
            "document_type": d.document_type,
            "title": d.title,
            "court": d.court,
            "decision_date": d.decision_date,
        }
        for d in all_docs
    }
    engine = GraphRAGEngine(hybrid, kg, doc_meta_by_id)

    all_queries = {
        q["query_id"]: q
        for q in (
            json.loads(ln)
            for ln in read_text_exact(resolve_data_path("data/evaluation/retrieval_queries.jsonl")).splitlines()
            if ln.strip()
        )
    }

    graphrag_results: dict[str, Any] = {}
    for qid in GRAPH_EVAL_QUERY_IDS:
        q = all_queries[qid]
        mf = filter_from_query_record(q)
        off_res = engine.query(q["question"], top_k=5, metadata_filter=mf, enable_graph=False, local_files_only=True)
        on_res = engine.query(q["question"], top_k=5, metadata_filter=mf, enable_graph=True, local_files_only=True)
        graphrag_results[qid] = {
            "query_id": qid,
            "question": q["question"],
            "active_filters": mf.explain_active(),
            "graph_off": {
                "top5_doc_ids": [e["document_id"] for e in off_res["text_evidence"]],
                "answer_status": off_res["evidence_answer"]["status"],
            },
            "graph_on": {
                "top5_doc_ids": [e["document_id"] for e in on_res["text_evidence"]],
                "graph_status": on_res["graph_status"],
                "seed_entities": on_res["graph_evidence"]["seed_entities"],
                "total_traversed_edges": on_res["graph_evidence"]["total_traversed_edges"],
                "connected_documents": on_res["graph_evidence"]["connected_documents"],
                "filtered_out_documents": on_res["graph_evidence"]["filtered_out_documents"],
                "unsuccessful_attempts": on_res["graph_evidence"]["unsuccessful_attempts"],
                "sample_traversed_edges": on_res["graph_evidence"]["traversed_edges"][:8],
                "answer_status": on_res["evidence_answer"]["status"],
            },
        }

    # Explicit negative/insufficient-graph test
    oos_res = engine.query(
        "What are the maritime salvage fees for deep-sea mining under outer space treaties?",
        top_k=5,
        enable_graph=True,
        local_files_only=True,
    )
    graphrag_results["INSUFFICIENT_GRAPH_TEST"] = {
        "question": oos_res["question"],
        "graph_status": oos_res["graph_status"],
        "answer_status": oos_res["evidence_answer"]["status"],
        "unsuccessful_attempts": oos_res["graph_evidence"]["unsuccessful_attempts"],
    }

    (out_dir / "q09_and_graphrag_eval.json").write_text(
        json.dumps(graphrag_results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    dense.release_model()

    elapsed = round(time.perf_counter() - t0, 2)
    logger.info(f"Stage 04 complete in {elapsed}s.")
    return {
        "elapsed_sec": elapsed,
        "statistics": stats,
        "graph_paths": {k: str(v) for k, v in kg_paths.items()},
        "visualization": str(png_path),
    }


if __name__ == "__main__":
    summary = run_stage04()
    print(json.dumps(summary, indent=2))
