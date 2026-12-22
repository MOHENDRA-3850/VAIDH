"""Stage 04 automated tests covering all 13 GraphRAG & legal knowledge graph requirements."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from configs.settings import ARTIFACTS_DIR
from vaidh.graphrag.corpus_selector import select_graph_corpus
from vaidh.graphrag.entity_extractor import (
    GraphEntity,
    extract_graph_entities,
    normalize_party_name,
)
from vaidh.graphrag.graph_queries import (
    cases_citing_case,
    cases_connected_via_section,
    cases_discussing_statute,
    cases_for_issue,
    find_paths_with_evidence,
    relationships_between_cases,
)
from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph
from vaidh.graphrag.relationship_extractor import (
    GraphRelationship,
    extract_graph_relationships,
)
from vaidh.retrieval.corpus_loader import load_full_corpus

STAGE04_DIR = ARTIFACTS_DIR / "stage04"


def _build_in_memory():
    all_docs, _ = load_full_corpus(strict_verify=True)
    selected, sel_report = select_graph_corpus(all_docs)
    entities = extract_graph_entities(selected)
    rels, rejected = extract_graph_relationships(selected, entities)
    kg = LegalKnowledgeGraph.build(entities, rels)
    return selected, sel_report, entities, rels, rejected, kg


def test_public_only_graph_corpus_selection_and_client_privacy() -> None:
    all_docs, _ = load_full_corpus(strict_verify=True)
    selected, report = select_graph_corpus(all_docs)
    assert 10 <= len(selected) <= 15
    assert report["private_client_documents_included"] == 0
    assert any(d.document_id == "statute-contract-extract" for d in selected)
    assert all(d.matter_id is None and d.scope == "public_corpus" for d in selected)

    # Attempting to sneak a private document into entity extraction MUST raise PermissionError
    fake_private = replace(all_docs[0], matter_id="matter-a", scope="private_matter-a")
    with pytest.raises(PermissionError):
        extract_graph_entities([fake_private])


def test_entity_extraction_and_disambiguation() -> None:
    selected, _, entities, _, _, _ = _build_in_memory()
    etypes = {e.entity_type for e in entities.values()}
    assert {"LegalCase", "Court", "Judge", "Statute", "StatutorySection", "Party", "LegalIssue", "LegalPrinciple", "Date"}.issubset(etypes)

    # Distinct cases sharing 'Saw Pipes' name MUST remain separate nodes
    assert "case:sc-2438a5933b0f5db1" in entities  # ONGC vs Saw Pipes (2003)
    assert "case:sc-74f1b1c23655d62b" in entities  # State of Gujarat vs Saw Pipes (2023)
    assert entities["case:sc-2438a5933b0f5db1"].canonical_name != entities["case:sc-74f1b1c23655d62b"].canonical_name

    # Statute extract has Section 74 node
    assert "section:ICA-1872-S74" in entities


def test_entity_normalization() -> None:
    assert normalize_party_name("M/S. Kailash Nath Associates") == "Kailash Nath Associates"
    assert normalize_party_name("K.N. Modi & Ors.") == "K.N. Modi"
    assert normalize_party_name("Delhi Development Authority & Anr.") == "Delhi Development Authority"


def test_relationship_extraction_provenance_and_unsupported_rejection() -> None:
    selected, _, entities, rels, rejected, _ = _build_in_memory()
    doc_map = {d.document_id: d for d in selected}
    assert len(rels) > 0
    for r in rels:
        assert r.document_id in doc_map
        assert r.evidence_quote
        assert r.extraction_method
        assert r.verification_status in ("extracted_explicit", "inferred_contextual")
        if r.offset_start is not None and r.offset_end is not None:
            assert doc_map[r.document_id].text[r.offset_start : r.offset_end] == r.evidence_quote

    # State of Gujarat vs Saw Pipes (2023) MUST NOT have a false citation edge to ONGC vs Saw Pipes (2003)
    false_cites = [
        r for r in rels
        if r.source_entity == "case:sc-74f1b1c23655d62b"
        and r.target_entity == "case:sc-2438a5933b0f5db1"
        and r.relation_type == "CASE_CITES_CASE"
    ]
    assert false_cites == []
    assert any(rej["reason"] == "ambiguous_party_name_not_citation_to_ongc_2003" for rej in rejected)

    # Citation edges explicitly warn citation != followed/approved
    cite_edges = [r for r in rels if r.relation_type == "CASE_CITES_CASE"]
    assert len(cite_edges) >= 5
    assert all("does NOT imply" in r.note for r in cite_edges)


def test_multidigraph_directionality_multiple_edges_and_reload(tmp_path: Path) -> None:
    e_a = GraphEntity("case:A", "LegalCase", "Case A")
    e_b = GraphEntity("case:B", "LegalCase", "Case B")
    rels = [
        GraphRelationship("case:A", "CASE_CITES_CASE", "case:B", "docA", "cites B", 0, 7, "test", "extracted_explicit", 1.0),
        GraphRelationship("case:A", "CASE_DISTINGUISHES_CASE", "case:B", "docA", "distinguishes B", 8, 23, "test", "inferred_contextual", 0.7),
    ]
    kg = LegalKnowledgeGraph.build({"case:A": e_a, "case:B": e_b}, rels)
    assert kg.graph.is_directed() is True
    assert kg.graph.is_multigraph() is True
    assert kg.graph.number_of_edges("case:A", "case:B") == 2
    assert kg.graph.number_of_edges("case:B", "case:A") == 0

    kg.save(tmp_path)
    reloaded = LegalKnowledgeGraph.load(tmp_path)
    assert reloaded.graph.number_of_nodes() == 2
    assert reloaded.graph.number_of_edges() == 2
    assert reloaded.graph.number_of_edges("case:A", "case:B") == 2


def test_graph_queries_correctness() -> None:
    _, _, _, _, _, kg = _build_in_memory()

    citing_fc = cases_citing_case(kg, "case:sc-796c056cd27c4167")
    citing_ids = {r["case"]["entity_id"] for r in citing_fc}
    assert "case:sc-7e4e483983b04ca5" in citing_ids  # Maula Bux cites Fateh Chand
    assert "case:sc-2438a5933b0f5db1" in citing_ids  # ONGC vs Saw Pipes cites Fateh Chand

    sec74_cases = cases_connected_via_section(kg, "section:ICA-1872-S74")
    assert len(sec74_cases) >= 3

    ica_cases = cases_discussing_statute(kg, "statute:contract-act-1872")
    assert len(ica_cases) >= 3

    no_dues = cases_for_issue(kg, "issue:no-dues-full-settlement")
    assert len(no_dues) >= 1

    between = relationships_between_cases(kg, "case:sc-2438a5933b0f5db1", "case:sc-796c056cd27c4167")
    assert any(e["relation_type"] == "CASE_CITES_CASE" for e in between)

    paths = find_paths_with_evidence(kg, "case:sc-2438a5933b0f5db1", "statute:contract-act-1872", max_hops=3)
    assert len(paths) >= 1
    assert all(p["edges"] for p in paths)


def test_persisted_stage04_artifacts_and_q09_graphrag_integration() -> None:
    for fn in (
        "graph_corpus_selection.json",
        "graph_entities.json",
        "graph_relationships.json",
        "graph_statistics.json",
        "legal_knowledge_graph.graphml",
        "legal_knowledge_graph.json",
        "legal_knowledge_graph.png",
        "sample_graph_queries.json",
        "q09_and_graphrag_eval.json",
    ):
        assert (STAGE04_DIR / fn).is_file(), f"Missing artifact: {fn}"

    reloaded = LegalKnowledgeGraph.load(STAGE04_DIR)
    stats = json.loads((STAGE04_DIR / "graph_statistics.json").read_text(encoding="utf-8"))
    assert reloaded.graph.number_of_nodes() == stats["num_nodes"]
    assert reloaded.graph.number_of_edges() == stats["num_edges"]
    assert stats["provenance_verified_edges"] == stats["num_edges"]

    # No private client tokens anywhere in graph node IDs or names
    for nid, data in reloaded.graph.nodes(data=True):
        combined = f"{nid} {data.get('canonical_name', '')}".lower()
        assert "matter-a" not in combined
        assert "matter-b" not in combined
        assert "a-cedar-741" not in combined
        assert "b-lotus-963" not in combined

    # Verify Q09 graph traversal & filter safety
    eval_data = json.loads((STAGE04_DIR / "q09_and_graphrag_eval.json").read_text(encoding="utf-8"))
    q09 = eval_data["Q09"]
    assert q09["graph_off"]["top5_doc_ids"][0] == "statute-contract-extract"
    assert q09["graph_on"]["graph_status"] == "graph_evidence_found"
    assert any(d["document_id"] == "statute-contract-extract" for d in q09["graph_on"]["connected_documents"])

    # Verify insufficient-graph test abstains cleanly
    oos = eval_data["INSUFFICIENT_GRAPH_TEST"]
    assert oos["graph_status"] == "insufficient_graph_evidence"
    assert oos["answer_status"] == "insufficient_evidence"
