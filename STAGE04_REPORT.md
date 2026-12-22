# VAIDH — Stage 04 Report
## Legal Knowledge Graph & GraphRAG Implementation

**Generated:** 2026-12-20  
**Environment:** `.venv` (`Python 3.12.1`, `networkx 3.7`, `Pillow 13.0.0`, integrating read-only Stage 03 `HybridRetriever`)  
**Overall Stage 04 Status:** **`COMPLETED`** — Public 13-record `MultiDiGraph` built, persisted, visualized (PNG + SVG), queried, integrated with Stage 03 Hybrid search (keeping text vs graph evidence separate), evaluated qualitatively on Q01/Q02/Q09 + insufficient-evidence test, and verified with **`56/56`** passing tests. **Stage 05 (Reranker) and Stage 07 (Meeting fine-tuning) have NOT been started.**

---

## 1. Exact Graph Summary Statistics (`artifacts/stage04/graph_statistics.json`)

| Metric | Verified Actual Value |
| --- | --- |
| **Selected public documents** | **`13`** (`10` Supreme Court judgments + `3` statutory extracts; **`0` private client docs**) |
| **Graph backend** | `NetworkX MultiDiGraph` (`is_directed=True`, `is_multigraph=True`, `density=0.01709`) |
| **Total nodes** | **`80`** |
| **Unique entity types** | **`9`** (`Court: 1`, `Date: 10`, `Judge: 23`, `LegalCase: 10`, `LegalIssue: 5`, `LegalPrinciple: 3`, `Party: 19`, `Statute: 3`, `StatutorySection: 6`) |
| **Total edges** | **`108`** |
| **Unique relationship types** | **`8`** (`CASE_APPLIES_SECTION: 13`, `CASE_CITES_CASE: 9`, `CASE_CONCERNS_ISSUE: 26`, `CASE_CONCERNS_PARTY: 20`, `CASE_DECIDED_BY_COURT: 10`, `CASE_HAS_JUDGE: 24`, `CASE_INTERPRETS_STATUTE: 3`, `STATUTE_CONTAINS_SECTION: 3`) |
| **Provenance-verified edges** | **`108 / 108` (100%)** — every edge stores `document_id`, `evidence_quote`, offsets (where text-extracted), `extraction_method`, and `verification_status` |
| **Relationship verification breakdown** | `extracted_explicit`: **`108`** · `inferred_contextual`: **`0`** · manually spot-verified key paths (`ONGC → Fateh Chand`, `Contract Act → Section 74`, `Saw Pipes` disambiguation): **`0` fabricated overrules/distinctions** |
| **Unsupported / ambiguous rejected candidates** | **`10`** (`9` bare statute mentions without interpretive cues + **`1` corporate `"Saw Pipes"` collision rejected**) |
| **Privacy / Client isolation test** | **`PASSED`** (0 private tokens in graph; `extract_graph_entities` raises `PermissionError` on non-public records) |
| **Pipeline runtime** | **`25.45s`** (including reloading Stage 03 BGE model + running Q01/Q02/Q09/OOS GraphRAG) |
| **Full test suite (Stages 01–04)** | **`56 passed in 47.21s`** (`PYTEST_EXIT=0`, 0 failures, 0 warnings) |

---

## 2. Selected Public Graph Corpus (`13` Records, `artifacts/stage04/graph_corpus_selection.json`)

| Document ID | Type | Date | Split | Selection Rationale |
| --- | --- | --- | --- | --- |
| `statute-contract-extract` | `statutory_extract` | `None` | `shared_public_reference` | **Q09 gold source**; Contract Act pp.29–32 (Sections 73, **74**, 75) |
| `statute-arbitration-extract` | `statutory_extract` | `None` | `shared_public_reference` | Public statutory extract; Arbitration Act pp.9–10 |
| `statute-limitation-extract` | `statutory_extract` | `None` | `shared_public_reference` | Public statutory extract; Limitation Act p.10 |
| `sc-796c056cd27c4167` | `judgment` | `1963-01-15` | `public_eval` | **Q01 gold**; *Fateh Chand vs Balkishan Das* (Section 74 penalty) |
| `sc-7e4e483983b04ca5` | `judgment` | `1969-08-19` | `public_eval` | **Q02 gold**; *Maula Bux vs Union Of India* (cites *Fateh Chand*) |
| `sc-2438a5933b0f5db1` | `judgment` | `2003-04-17` | `public_eval` | **Q03 gold**; *ONGC vs Saw Pipes Ltd* (cites *Fateh Chand* & *Maula Bux*) |
| `sc-a2ed0c333c005b26` | `judgment` | `2015-01-09` | `train` | *Kailash Nath Associates vs DDA* (cites *Fateh Chand*, *Maula Bux*, *Saw Pipes*; public-graph valid, **blacklisted from Task 3 reranker training**) |
| `sc-8fcec41b4f558d04` | `judgment` | `1953-11-16` | `public_eval` | **Q07 gold**; *Satyabrata Ghose* (Section 56 impossibility) |
| `sc-ab2a746e4d3deaf9` | `judgment` | `2008-09-18` | `public_eval` | **Q10 gold**; *National Insurance vs Boghara Polyfab* (no-dues & s.11) |
| `sc-efbf193a24e75f12` | `judgment` | `2011-01-14` | `public_eval` | **Q04/Q10 gold**; *R.L. Kalathia* (cites *Boghara Polyfab*) |
| `sc-4c4284c9c3e39208` | `judgment` | `1988-03-24` | `public_eval` | **Q05 gold**; *Inder Singh Rekhi* (arbitration dispute accrual) |
| `sc-abaf0e20b5b849c1` | `judgment` | `2021-03-10` | `public_eval` | **Q06 gold**; *BSNL vs Nortel Networks* (cites *Boghara* & *Inder Singh Rekhi*) |
| `sc-74f1b1c23655d62b` | `judgment` | `2023-04-17` | `train` | **Entity disambiguation test**: *State of Gujarat vs M/S. Saw Pipes Ltd* (must NOT merge with *ONGC vs Saw Pipes* 2003!) |

*(Zero Stage 03 retrieval metrics or frozen candidate pools were altered.)*

---

## 3. Disambiguation & Unsupported Relationship Rejection

- **No Citation-Equals-Approval Assumption:** Every `CASE_CITES_CASE` edge explicitly records: *"Citation records mention only — does NOT imply the cited case was followed or approved."*
- **Name-Collision Rejection (`Saw Pipes`):** `sc-74f1b1c23655d62b` (*State of Gujarat vs M/S. Saw Pipes Ltd*, 2023) mentions `"Saw Pipes"` as a party name — **not** a citation to *ONGC vs Saw Pipes Ltd* (2003). Both nodes remain strictly separate, and the candidate edge was logged under `rejected_or_ambiguous_candidates` (`ambiguous_party_name_not_citation_to_ongc_2003`).
- **Bare Statute Mention Rejection:** `9` statute mentions without adjacent interpretive/section cues were rejected rather than promoted to `CASE_INTERPRETS_STATUTE`.

---

## 4. Qualitative Q09 & 3-Case GraphRAG Evaluation (`artifacts/stage04/q09_and_graphrag_eval.json`)

*(No ground-truth graph benchmark is supplied; reported honestly as qualitative traversal + filter-safety evaluation alongside unchanged Stage 03 Hybrid `text_evidence`.)*

| Query | Active Filters | Graph Status | Seed Entities | Edges Traversed | Connected (Filter-Safe) Docs | Filtered-Out Docs | Key Observation |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| **Q09** | `document_type='statutory_extract'` | `graph_evidence_found` | `section:ICA-1872-S74`, `statute:contract-act-1872` | `9` | `statute-contract-extract` | `sc-2438...`, `sc-796c...`, `sc-7e4e...`, `sc-a2ed...` | Missing `court`/`decision_date` on `statute-contract-extract` did **not** exclude it; judgments properly filtered out under `statutory_extract`. |
| **Q01** | `SC`, `<=2005-12-31` | `graph_evidence_found` | `section:ICA-1872-S74`, `case:sc-2438a5933b0f5db1` | `11` | `ONGC (2003)`, **`Fateh Chand (1963)`**, `Maula Bux (1969)` | `statute-contract-extract`, `Kailash Nath (2015)`, `statute-arbitration-extract` | Filter-safe traversal surfaces `Fateh Chand` via `ONGC` + Section 74 while **strictly blocking post-2005 `Kailash Nath (2015)`** and null-date statutes. |
| **Q02** | `SC`, `<=2005-12-31` | `graph_evidence_found` | `case:sc-2438a5933b0f5db1` | `7` | `Fateh Chand (1963)`, **`Maula Bux (1969)`** | `statute-contract-extract`, `statute-arbitration-extract` | **Concrete GraphRAG benefit:** Stage 03 Hybrid top-5 missed `sc-7e4e483983b04ca5` (*Maula Bux* gold) in favor of sibling `sc-26aa2adfaf277f30`; following `ONGC → Maula Bux` graph link recovers the exact gold document ID! |
| **OOS Test** (`maritime salvage ... outer space`) | `public_corpus` | **`insufficient_graph_evidence`** | `[]` | `0` | `[]` | `[]` | Clean honest abstention (`answer_status='insufficient_evidence'`). |

---

## 5. Visualization & Zero Extra Dependencies
- Implemented `vaidh/graphrag/graph_visualizer.py` using `NetworkX spring_layout` + **Pillow PNG** (`artifacts/stage04/legal_knowledge_graph.png`) and crisp **vector SVG** (`artifacts/stage04/legal_knowledge_graph.svg`) — avoided installing `matplotlib` unnecessarily.
- Shows `LegalCase`, `Statute`, `StatutorySection`, and `Court` with distinct colors/shapes, readable labels, directional arrows, legend box (border expanded to `y=392` after visual inspection), and zero private client data.

---

## 6. Full Test Suite Results (`logs/stage04_pytest.log`)
- **`56 passed in 47.21s`** (`PYTEST_EXIT=0`, 0 failures, 0 warnings).
  - Stage 01: `test_data_integrity.py` (5/5), `test_smoke.py` (10/10)
  - Stage 02: `test_ingestion.py` (7/7), `test_ocr.py` (7/7), `test_registry.py` (3/3), `test_security.py` (4/4), `test_chunking.py` (3/3)
  - Stage 03: `test_retrieval.py` (10/10)
  - Stage 04: `test_graphrag.py` (**7/7** covering all 13 requirements: public-only/privacy, entity extraction & disambiguation, normalization, provenance & unsupported rejection, MultiDiGraph directionality/multi-edges/reload, all 6 graph queries, persisted artifacts & Q09/OOS integration).

---

## 7. Deliverables Created
- **Code (`vaidh/graphrag/`):** `corpus_selector.py`, `entity_extractor.py`, `relationship_extractor.py`, `knowledge_graph.py`, `graph_queries.py`, `graphrag_engine.py`, `graph_visualizer.py`
- **Script & Tests:** `scripts/run_stage04.py`, `tests/test_graphrag.py`
- **Artifacts (`artifacts/stage04/`):** `graph_corpus_selection.json`, `graph_entities.json`, `graph_relationships.json`, `graph_statistics.json`, `legal_knowledge_graph.{graphml, json, png, svg}`, `sample_graph_queries.json`, `q09_and_graphrag_eval.json`
- **Logs & Reports:** `logs/stage04.jsonl`, `logs/stage04_pytest.log`, `STAGE04_REPORT.md`, updated `PROJECT_STRUCTURE.md` & `REQUIREMENT_TRACEABILITY.md`

**Stopped after Stage 04 — awaiting your review and approval before starting Stage 05.**
