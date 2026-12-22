"""Deterministic public-only graph corpus selection (13 records, within 10-15 limit).

Strict rules:
- Only public corpus records from `data/clean_corpus/documents.jsonl` (`matter_id=None`).
- Zero private Client A (`matter-a`) or Client B (`matter-b`) records.
- Includes Contract Act extract (Q09, Section 74), Arbitration & Limitation extracts,
  key Section 73/74/56/11 Supreme Court judgments, and a deliberate name-collision
  disambiguation case (`sc-74f1b1c23655d62b`, State of Gujarat vs Saw Pipes Ltd, 2023).
"""

from __future__ import annotations

from typing import Any

from vaidh.retrieval.corpus_loader import CorpusDocument

# Exact 13 selected public document IDs and selection rationale
SELECTED_GRAPH_DOCS: tuple[tuple[str, str], ...] = (
    ("statute-contract-extract", "Q09 gold statutory source; Indian Contract Act, 1872 pp.29-32 (Sections 73, 74, 75)."),
    ("statute-arbitration-extract", "Public statutory extract; Arbitration and Conciliation Act, 1996 pp.9-10."),
    ("statute-limitation-extract", "Public statutory extract; Limitation Act, 1963 p.10."),
    ("sc-796c056cd27c4167", "Q01 gold judgment; Fateh Chand vs Balkishan Das (1963) — leading Section 74 penalty precedent."),
    ("sc-7e4e483983b04ca5", "Q02 gold judgment; Maula Bux vs Union of India (1969) — cites Fateh Chand, applies Section 74."),
    ("sc-2438a5933b0f5db1", "Q03 gold judgment; ONGC vs Saw Pipes Ltd (2003) — cites Fateh Chand & Maula Bux, applies Sections 73/74/56."),
    ("sc-a2ed0c333c005b26", "Public Supreme Court judgment; Kailash Nath Associates vs DDA (2015) — cites Fateh Chand, Maula Bux & Saw Pipes, applies Sections 73/74. (Blacklisted from Task 3 reranker training; public-graph valid.)"),
    ("sc-8fcec41b4f558d04", "Q07 gold judgment; Satyabrata Ghose vs Mugneeram Bangur (1953) — Section 56 impossibility."),
    ("sc-ab2a746e4d3deaf9", "Q10 gold judgment; National Insurance vs Boghara Polyfab (2008) — no-dues certificate & Section 11."),
    ("sc-efbf193a24e75f12", "Q04/Q10 gold judgment; R.L. Kalathia & Co vs State of Gujarat (2011) — cites Boghara Polyfab on no-dues."),
    ("sc-4c4284c9c3e39208", "Q05 gold judgment; Inder Singh Rekhi vs DDA (1988) — when arbitration dispute arises."),
    ("sc-abaf0e20b5b849c1", "Q06 gold judgment; BSNL vs Nortel Networks (2021) — cites Boghara Polyfab & Inder Singh Rekhi; limitation/Section 11."),
    ("sc-74f1b1c23655d62b", "Entity disambiguation case; State of Gujarat vs M/S. Saw Pipes Ltd (2023) — distinct case sharing 'Saw Pipes' name with ONGC (2003)."),
)

# Three chosen public evaluation queries for Task 2.2 GraphRAG evaluation (must include Q09)
GRAPH_EVAL_QUERY_IDS: tuple[str, ...] = ("Q01", "Q02", "Q09")


def select_graph_corpus(documents: list[CorpusDocument]) -> tuple[list[CorpusDocument], dict[str, Any]]:
    """Select the 13 public legal records and verify strict public-only compliance."""
    by_id = {d.document_id: d for d in documents}
    selected: list[CorpusDocument] = []
    rationale_rows: list[dict[str, Any]] = []

    for doc_id, reason in SELECTED_GRAPH_DOCS:
        if doc_id not in by_id:
            raise KeyError(f"Selected graph document not found in public corpus: {doc_id}")
        doc = by_id[doc_id]
        if doc.matter_id is not None or doc.scope != "public_corpus":
            raise PermissionError(
                f"Refusing to insert non-public document into shared knowledge graph: {doc_id}"
            )
        selected.append(doc)
        rationale_rows.append(
            {
                "document_id": doc.document_id,
                "case_family_id": doc.case_family_id,
                "document_type": doc.document_type,
                "title": doc.title,
                "court": doc.court,
                "decision_date": doc.decision_date,
                "split": doc.split,
                "word_count": doc.word_count,
                "scope": doc.scope,
                "selection_reason": reason,
            }
        )

    assert 10 <= len(selected) <= 15, f"Graph corpus must have 10-15 docs, got {len(selected)}"
    assert any(d.document_type == "statutory_extract" for d in selected)
    assert any(d.document_id == "statute-contract-extract" for d in selected)

    report: dict[str, Any] = {
        "selected_count": len(selected),
        "allowed_range": [10, 15],
        "judgment_count": sum(1 for d in selected if d.document_type == "judgment"),
        "statutory_extract_count": sum(1 for d in selected if d.document_type == "statutory_extract"),
        "private_client_documents_included": 0,
        "graph_eval_queries": list(GRAPH_EVAL_QUERY_IDS),
        "documents": rationale_rows,
    }
    return selected, report
