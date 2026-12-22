"""GraphRAG engine integrating the public NetworkX knowledge graph with Stage 03 Hybrid Search.

Design guarantees:
- Keeps `text_evidence` (from Stage 03 Hybrid RRF) strictly separated from `graph_evidence`.
- Respects court/date/document_type metadata filters on ALL graph-traversed records
  (never bypasses filters; e.g., Q09 retains statute-contract-extract because filters are None,
   while Q01 excludes post-2005 judgments like Kailash Nath [2015]).
- Never modifies Stage 03 indexes, metrics, or frozen candidate pools.
- Explicitly reports `insufficient_graph_evidence` when no supported link connects the query.
"""

from __future__ import annotations

import json
import re
from typing import Any

from vaidh.graphrag.entity_extractor import CANONICAL_SECTIONS, CANONICAL_STATUTES, ISSUE_PATTERNS
from vaidh.graphrag.graph_queries import (
    _format_edge,
    cases_connected_via_section,
    cases_discussing_statute,
    cases_for_issue,
)
from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph
from vaidh.retrieval.evidence_answer import build_evidence_answer
from vaidh.retrieval.filters import MetadataFilter
from vaidh.retrieval.hybrid_retriever import HybridRetriever


def identify_query_graph_entities(query: str, kg: LegalKnowledgeGraph) -> list[str]:
    """Identify canonical statutes, sections, and issues explicitly mentioned in `query`."""
    found: list[str] = []
    seen: set[str] = set()
    g = kg.graph

    for sec_id, _name, _parent, pat in CANONICAL_SECTIONS:
        if pat.search(query) and sec_id in g and sec_id not in seen:
            found.append(sec_id)
            seen.add(sec_id)

    for stat_id, _name, pat in CANONICAL_STATUTES:
        if pat.search(query) and stat_id in g and stat_id not in seen:
            found.append(stat_id)
            seen.add(stat_id)

    for iss_id, _name, _itype, pat in ISSUE_PATTERNS:
        if pat.search(query) and iss_id in g and iss_id not in seen:
            found.append(iss_id)
            seen.add(iss_id)

    # Also match distinctive short case names in query
    case_hints = {
        "fateh chand": "case:sc-796c056cd27c4167",
        "maula bux": "case:sc-7e4e483983b04ca5",
        "saw pipes": "case:sc-2438a5933b0f5db1",
        "satyabrata": "case:sc-8fcec41b4f558d04",
        "boghara": "case:sc-ab2a746e4d3deaf9",
        "kalathia": "case:sc-efbf193a24e75f12",
        "inder singh rekhi": "case:sc-4c4284c9c3e39208",
        "nortel": "case:sc-abaf0e20b5b849c1",
    }
    q_low = query.lower()
    for hint, cid in case_hints.items():
        if hint in q_low and cid in g and cid not in seen:
            found.append(cid)
            seen.add(cid)

    return found


def _doc_passes_filter(doc_meta: dict[str, Any], mf: MetadataFilter) -> bool:
    """Check whether a graph-referenced public document obeys `mf`."""
    probe = {
        "document_id": doc_meta.get("document_id"),
        "case_family_id": doc_meta.get("case_family_id"),
        "document_type": doc_meta.get("document_type", "judgment"),
        "court": doc_meta.get("court"),
        "decision_date": doc_meta.get("decision_date"),
        "title": doc_meta.get("canonical_name", ""),
        "scope": "public_corpus",
        "matter_id": None,
    }
    return mf.matches(probe)


class GraphRAGEngine:
    """Combines Stage 03 Hybrid RRF retrieval with filter-safe public graph traversal."""

    def __init__(
        self,
        hybrid: HybridRetriever,
        kg: LegalKnowledgeGraph,
        doc_metadata_by_id: dict[str, dict[str, Any]],
    ) -> None:
        self.hybrid = hybrid
        self.kg = kg
        self.doc_metadata_by_id = doc_metadata_by_id

    def query(
        self,
        question: str,
        *,
        top_k: int = 5,
        metadata_filter: MetadataFilter | None = None,
        enable_graph: bool = True,
        local_files_only: bool = True,
    ) -> dict[str, Any]:
        """Run Hybrid retrieval and optional filter-safe graph traversal, keeping evidence separate."""
        mf = metadata_filter or MetadataFilter(scope="public_corpus")
        hybrid_hits = self.hybrid.search(
            question,
            top_k=top_k,
            metadata_filter=mf,
            local_files_only=local_files_only,
        )
        base_answer = build_evidence_answer(question, hybrid_hits)

        text_evidence = [
            {
                "rank": h.rank,
                "score": round(h.score, 6),
                "chunk_id": h.chunk.chunk_id,
                "document_id": h.chunk.document_id,
                "title": h.chunk.title,
                "document_type": h.chunk.document_type,
                "offset_start": h.chunk.offset_start,
                "offset_end": h.chunk.offset_end,
                "page_numbers": list(h.chunk.page_numbers),
                "excerpt": h.chunk.text[:260],
            }
            for h in hybrid_hits
        ]

        if not enable_graph:
            return {
                "question": question,
                "graph_enabled": False,
                "active_filters": mf.explain_active(),
                "text_evidence": text_evidence,
                "graph_status": "disabled",
                "graph_evidence": {"seed_entities": [], "traversed_edges": [], "connected_documents": [], "filtered_out_documents": []},
                "evidence_answer": base_answer,
            }

        g = self.kg.graph
        seed_entities = identify_query_graph_entities(question, self.kg)
        # Also seed from top-2 Hybrid retrieved docs present in graph
        for h in hybrid_hits[:2]:
            did = h.chunk.document_id
            for prefix in ("case:", "statute:"):
                cand = f"{prefix}{did}"
                if cand in g and cand not in seed_entities:
                    seed_entities.append(cand)
            if did == "statute-contract-extract" and "statute:contract-act-1872" not in seed_entities:
                seed_entities.append("statute:contract-act-1872")

        if not seed_entities:
            return {
                "question": question,
                "graph_enabled": True,
                "active_filters": mf.explain_active(),
                "text_evidence": text_evidence,
                "graph_status": "insufficient_graph_evidence",
                "graph_evidence": {
                    "seed_entities": [],
                    "traversed_edges": [],
                    "connected_documents": [],
                    "filtered_out_documents": [],
                    "unsuccessful_attempts": [
                        "No query terms or top retrieved documents matched entities in the 13-document public knowledge graph."
                    ],
                },
                "evidence_answer": base_answer,
            }

        traversed_edges: list[dict[str, Any]] = []
        connected_docs: dict[str, dict[str, Any]] = {}
        filtered_out_docs: list[dict[str, Any]] = []
        unsuccessful_attempts: list[str] = []
        seen_edge_keys: set[str] = set()

        def _consider_doc(doc_id: str, via_relation: str, edge_dict: dict[str, Any]) -> None:
            meta = self.doc_metadata_by_id.get(doc_id)
            if meta is None:
                return
            if _doc_passes_filter(meta, mf):
                connected_docs.setdefault(
                    doc_id,
                    {
                        "document_id": doc_id,
                        "title": meta.get("title"),
                        "document_type": meta.get("document_type"),
                        "court": meta.get("court"),
                        "decision_date": meta.get("decision_date"),
                        "via_relation": via_relation,
                        "supporting_edge_doc": edge_dict.get("document_id"),
                    },
                )
            else:
                filtered_out_docs.append(
                    {
                        "document_id": doc_id,
                        "title": meta.get("title"),
                        "decision_date": meta.get("decision_date"),
                        "document_type": meta.get("document_type"),
                        "reason": "excluded_by_active_metadata_filter",
                    }
                )

        for eid in seed_entities:
            ntype = g.nodes[eid].get("entity_type")
            if ntype == "StatutorySection":
                # Link parent statute extract if allowed by filters
                for u, v, key, data in g.in_edges(eid, keys=True, data=True):
                    if data.get("relation_type") == "STATUTE_CONTAINS_SECTION":
                        ed = _format_edge(u, v, key, data, g)
                        if key not in seen_edge_keys:
                            seen_edge_keys.add(key)
                            traversed_edges.append(ed)
                        _consider_doc(str(data["document_id"]), "STATUTE_CONTAINS_SECTION", ed)
                # Connected cases applying this section
                for item in cases_connected_via_section(self.kg, eid):
                    ed = item["edge"]
                    if ed["edge_key"] not in seen_edge_keys:
                        seen_edge_keys.add(ed["edge_key"])
                        traversed_edges.append(ed)
                    _consider_doc(str(ed["document_id"]), "CASE_APPLIES_SECTION", ed)

            elif ntype == "Statute":
                for item in cases_discussing_statute(self.kg, eid):
                    ed = item["edge"]
                    if ed["edge_key"] not in seen_edge_keys:
                        seen_edge_keys.add(ed["edge_key"])
                        traversed_edges.append(ed)
                    _consider_doc(str(ed["document_id"]), str(ed["relation_type"]), ed)

            elif ntype in ("LegalIssue", "LegalPrinciple"):
                for item in cases_for_issue(self.kg, eid):
                    ed = item["edge"]
                    if ed["edge_key"] not in seen_edge_keys:
                        seen_edge_keys.add(ed["edge_key"])
                        traversed_edges.append(ed)
                    _consider_doc(str(ed["document_id"]), "CASE_CONCERNS_ISSUE", ed)

            elif ntype == "LegalCase":
                for u, v, key, data in g.out_edges(eid, keys=True, data=True):
                    if data.get("relation_type") in {
                        "CASE_CITES_CASE",
                        "CASE_APPLIES_SECTION",
                        "CASE_INTERPRETS_STATUTE",
                    }:
                        ed = _format_edge(u, v, key, data, g)
                        if key not in seen_edge_keys:
                            seen_edge_keys.add(key)
                            traversed_edges.append(ed)
                        target_doc = json.loads(g.nodes[v].get("metadata_json") or "{}").get("document_id")
                        if target_doc:
                            _consider_doc(str(target_doc), str(data["relation_type"]), ed)

        if not traversed_edges:
            unsuccessful_attempts.append(
                f"Seed entities {seed_entities} had zero matching relationship edges."
            )
            graph_status = "insufficient_graph_evidence"
        elif not connected_docs and filtered_out_docs:
            unsuccessful_attempts.append(
                "Connected graph nodes existed but were all excluded by the active court/date/document_type filter "
                "(e.g., statutory extract excluded by date filter or post-2005 cases excluded by decision_date_to)."
            )
            graph_status = "graph_evidence_filtered_out"
        else:
            graph_status = "graph_evidence_found"

        # Deduplicate filtered_out_docs by document_id
        dedup_filtered = list({d["document_id"]: d for d in filtered_out_docs}.values())

        # Keep ordinary text_evidence and graph_evidence strictly separate!
        return {
            "question": question,
            "graph_enabled": True,
            "active_filters": mf.explain_active(),
            "text_evidence": text_evidence,
            "graph_status": graph_status,
            "graph_evidence": {
                "seed_entities": [
                    {"entity_id": e, "entity_type": g.nodes[e].get("entity_type"), "name": g.nodes[e].get("canonical_name")}
                    for e in seed_entities
                ],
                "traversed_edges": traversed_edges[:25],
                "total_traversed_edges": len(traversed_edges),
                "connected_documents": list(connected_docs.values()),
                "filtered_out_documents": dedup_filtered,
                "unsuccessful_attempts": unsuccessful_attempts,
            },
            "evidence_answer": base_answer,
            "separation_note": (
                "Ordinary Stage 03 Hybrid text_evidence and Stage 04 public graph_evidence are "
                "returned in separate fields so reviewers can inspect graph contributions independently."
            ),
        }
