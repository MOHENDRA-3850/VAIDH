"""Traceable legal knowledge graph queries over LegalKnowledgeGraph.

Every returned node/edge carries source document_id, evidence_quote, offsets,
extraction_method, and verification_status.
"""

from __future__ import annotations

import json
from typing import Any

import networkx as nx

from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph


def _format_edge(u: str, v: str, key: str, data: dict[str, Any], g: nx.MultiDiGraph) -> dict[str, Any]:
    return {
        "source_entity": u,
        "source_name": g.nodes[u].get("canonical_name", u),
        "relation_type": data.get("relation_type"),
        "target_entity": v,
        "target_name": g.nodes[v].get("canonical_name", v),
        "edge_key": key,
        "document_id": data.get("document_id"),
        "evidence_quote": data.get("evidence_quote"),
        "offset_start": data.get("offset_start"),
        "offset_end": data.get("offset_end"),
        "extraction_method": data.get("extraction_method"),
        "verification_status": data.get("verification_status"),
        "confidence": data.get("confidence"),
        "note": data.get("note", ""),
    }


def _node_meta(node_id: str, g: nx.MultiDiGraph) -> dict[str, Any]:
    data = g.nodes[node_id]
    meta = json.loads(data.get("metadata_json") or "{}")
    return {
        "entity_id": node_id,
        "entity_type": data.get("entity_type"),
        "canonical_name": data.get("canonical_name"),
        "metadata": meta,
    }


def cases_citing_case(kg: LegalKnowledgeGraph, target_case_id: str) -> list[dict[str, Any]]:
    """1. Find cases citing (or overruling/distinguishing) a given case node."""
    g = kg.graph
    if target_case_id not in g:
        return []
    results: list[dict[str, Any]] = []
    for u, v, key, data in g.in_edges(target_case_id, keys=True, data=True):
        if data.get("relation_type") in {
            "CASE_CITES_CASE",
            "CASE_OVERRULES_CASE",
            "CASE_DISTINGUISHES_CASE",
        }:
            results.append({"case": _node_meta(u, g), "edge": _format_edge(u, v, key, data, g)})
    results.sort(key=lambda r: (r["case"]["entity_id"], r["edge"]["relation_type"]))
    return results


def cases_discussing_statute(kg: LegalKnowledgeGraph, statute_id: str) -> list[dict[str, Any]]:
    """2. Find cases interpreting/discussing a particular statute (direct or via its sections)."""
    g = kg.graph
    if statute_id not in g:
        return []
    results: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for u, v, key, data in g.in_edges(statute_id, keys=True, data=True):
        if data.get("relation_type") == "CASE_INTERPRETS_STATUTE":
            results.append({"case": _node_meta(u, g), "edge": _format_edge(u, v, key, data, g), "via": None})
            seen.add((u, str(data.get("relation_type")), v))
    # Also include cases connected via STATUTE_CONTAINS_SECTION -> section <- CASE_APPLIES_SECTION
    for _, sec_id, sec_data in g.out_edges(statute_id, data=True):
        if sec_data.get("relation_type") != "STATUTE_CONTAINS_SECTION":
            continue
        for u, v, key, data in g.in_edges(sec_id, keys=True, data=True):
            if data.get("relation_type") == "CASE_APPLIES_SECTION":
                sig = (u, "CASE_APPLIES_SECTION", v)
                if sig not in seen:
                    seen.add(sig)
                    results.append(
                        {"case": _node_meta(u, g), "edge": _format_edge(u, v, key, data, g), "via": sec_id}
                    )
    results.sort(key=lambda r: (r["case"]["entity_id"], r["edge"]["relation_type"]))
    return results


def cases_for_issue(kg: LegalKnowledgeGraph, issue_id: str) -> list[dict[str, Any]]:
    """3. Find cases connected to a LegalIssue or LegalPrinciple."""
    g = kg.graph
    if issue_id not in g:
        return []
    results: list[dict[str, Any]] = []
    for u, v, key, data in g.in_edges(issue_id, keys=True, data=True):
        if data.get("relation_type") == "CASE_CONCERNS_ISSUE":
            results.append({"case": _node_meta(u, g), "edge": _format_edge(u, v, key, data, g)})
    results.sort(key=lambda r: r["case"]["entity_id"])
    return results


def relationships_between_cases(
    kg: LegalKnowledgeGraph, case_a: str, case_b: str
) -> list[dict[str, Any]]:
    """4. Return all directed edges (in either direction) between two legal cases."""
    g = kg.graph
    if case_a not in g or case_b not in g:
        return []
    results: list[dict[str, Any]] = []
    for u, v in ((case_a, case_b), (case_b, case_a)):
        if g.has_edge(u, v):
            for key, data in g[u][v].items():
                results.append(_format_edge(u, v, key, data, g))
    return results


def cases_connected_via_section(kg: LegalKnowledgeGraph, section_id: str) -> list[dict[str, Any]]:
    """5. Find all cases applying or referencing a given statutory section."""
    g = kg.graph
    if section_id not in g:
        return []
    results: list[dict[str, Any]] = []
    for u, v, key, data in g.in_edges(section_id, keys=True, data=True):
        if data.get("relation_type") == "CASE_APPLIES_SECTION":
            results.append({"case": _node_meta(u, g), "edge": _format_edge(u, v, key, data, g)})
    results.sort(key=lambda r: r["case"]["entity_id"])
    return results


def find_paths_with_evidence(
    kg: LegalKnowledgeGraph,
    source_id: str,
    target_id: str,
    *,
    max_hops: int = 3,
) -> list[dict[str, Any]]:
    """6. Find simple undirected paths (retaining true edge direction) up to `max_hops`."""
    g = kg.graph
    if source_id not in g or target_id not in g:
        return []
    und = g.to_undirected(as_view=True)
    raw_paths = list(nx.all_simple_paths(und, source=source_id, target=target_id, cutoff=max_hops))
    raw_paths.sort(key=lambda p: (len(p), p))

    formatted: list[dict[str, Any]] = []
    for path in raw_paths[:5]:
        hops: list[dict[str, Any]] = []
        for a, b in zip(path[:-1], path[1:]):
            if g.has_edge(a, b):
                key, data = next(iter(g[a][b].items()))
                hops.append(_format_edge(a, b, key, data, g))
            elif g.has_edge(b, a):
                key, data = next(iter(g[b][a].items()))
                hops.append(_format_edge(b, a, key, data, g))
        formatted.append({"nodes": path, "hop_count": len(hops), "edges": hops})
    return formatted
