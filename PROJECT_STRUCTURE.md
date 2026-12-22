# VAIDH — Proposed & Actual Project Structure

**Stage:** 01 Updated (Core skeleton, `configs/`, `logs/`, `vaidh/utils/`, OCR detection, and automated integrity/smoke tests created.)  
**Critical Rule:** The supplied assignment dataset (`Applied_AI_Student_Pack`) is strictly **read-only**. It is resolved via `configs/settings.py` (`VAIDH_DATA_ROOT`) and never modified or overwritten.

---

## Directory Tree

```text
VAIDH PROJECT/
├── REQUIREMENT_TRACEABILITY.md      # [Stage 00] 48-row requirement matrix
├── ARCHITECTURE.md                  # [Stage 00] System design & tech stack
├── PROJECT_STRUCTURE.md             # [Stage 01 updated] This directory blueprint
├── RISK_REGISTER.md                 # [Stage 00] Risk & fallback matrix
├── EXECUTION_ROADMAP.md             # [Stage 00] Sequential stage plan
├── ENVIRONMENT_REPORT.md            # [Stage 01] Verified environment & test results
├── INSTALLATION_GUIDE.md            # [Stage 01] Setup guide (Python 3.12 + Tesseract)
├── STAGE02_REPORT.md                # [Stage 02] Ingestion, OCR, registry, NER & chunking report
├── STAGE03_REPORT.md                # [Stage 03] Full-corpus BM25/Dense/Hybrid retrieval report
├── STAGE04_REPORT.md                # [Stage 04] 13-doc public GraphRAG & Q09 traversal report
├── STAGE05_REPORT.md                # [Stage 05] Reranker training, ablation & Q01-Q10 report
├── requirements.txt                 # [Stage 01] Top-level dependency spec
├── requirements-lock.txt            # [Stage 01] Exact frozen venv versions
│
├── configs/
│   ├── __init__.py
│   └── settings.py                  # [Stage 01] Paths, constants, seeds, dataset expectations
│
├── logs/
│   ├── pip_dry_run.log              # [Stage 01] Dependency resolution log
│   ├── pip_install.log              # [Stage 01] Full package installation log
│   ├── stage01_pytest.log           # [Stage 01] Initial 15/15 pytest log
│   ├── stage02.jsonl                # [Stage 02] Structured ingestion pipeline log
│   ├── stage02_pytest.log           # [Stage 02] 35/35 pre-OCR pytest log
│   ├── ocr_verification.log         # [Stage 02] Tesseract v5.5.3 OCR & CER log
│   ├── stage02_ocr_pytest.log       # [Stage 02] Full 39/39 post-OCR pytest log
│   ├── stage03.jsonl                # [Stage 03] Full-corpus indexing & eval telemetry log
│   ├── stage03_pytest.log           # [Stage 03] Full 49/49 pytest log
│   ├── stage04.jsonl                # [Stage 04] GraphRAG build & eval telemetry log
│   ├── stage04_pytest.log           # [Stage 04] Full 56/56 pytest log
│   ├── stage05.jsonl                # [Stage 05] Reranker training & eval telemetry log
│   └── stage05_pytest.log           # [Stage 05] Full 61/61 pytest log
│
├── vaidh/                           # Core modular Python package
│   ├── __init__.py
│   │
│   ├── utils/                       # [Stage 01] Shared core utilities
│   │   ├── __init__.py
│   │   ├── hashing.py               # SHA-256 bytes/text/streaming file hashing
│   │   ├── logging_config.py        # UTF-8 JSONL + console structured logging
│   │   ├── metrics.py               # CER, PRF1, Recall@K, MRR@K, claim & 12-class macro-F1
│   │   └── paths.py                 # Safe traversal-proof paths & exact UTF-8 reader
│   │
│   ├── storage/                     # [Stage 02] SQLite schema & connection manager
│   │   ├── __init__.py
│   │   └── database.py              # Tables: documents, duplicates, pages, ocr_results, entities, chunks, audit
│   │
│   ├── security/                    # [Stage 02] Client isolation AccessGuard
│   │   ├── __init__.py
│   │   └── access_control.py        # AccessContext, AccessDeniedError, audit logging
│   │
│   ├── ingestion/                   # [Stage 02] PDF/OCR extraction, NER, registry & chunking
│   │   ├── __init__.py
│   │   ├── ocr_config.py            # [Stage 01] Graceful Tesseract & eng/hin detection
│   │   ├── pdf_processor.py         # PyMuPDF discovery, page stats, scanned & Devanagari CMap checks
│   │   ├── ocr_processor.py         # pytesseract+Pillow pipeline (honest BLOCKED when unavailable)
│   │   ├── document_registry.py     # SHA-256 dedup, revisions, active_status & conflict detection
│   │   ├── ner.py                   # Rule-based legal NER w/ exact zero-based Unicode offsets
│   │   └── chunker.py               # Deterministic page/paragraph/sentence chunker w/ exact offsets
│   │
│   ├── retrieval/                   # [Stage 03] Full 244-doc BM25, Dense, Hybrid & cited answers
│   │   ├── __init__.py
│   │   ├── filters.py               # Strict metadata filters & public-scope isolation
│   │   ├── corpus_loader.py         # Deterministic 244-doc / 1,000,000-word loader
│   │   ├── retrieval_chunker.py     # Offset-preserving retrieval chunker (6,219 chunks)
│   │   ├── bm25_retriever.py        # Legal-aware BM25Okapi sparse retriever
│   │   ├── dense_retriever.py       # BGE-small-en-v1.5 + FAISS IndexFlatIP retriever
│   │   ├── hybrid_retriever.py      # RRF (k=60) combiner w/ overlap deduplication
│   │   └── evidence_answer.py       # Extractive source-linked answer & abstention layer
│   │
│   ├── graphrag/                    # [Stage 04] Public 13-doc NetworkX GraphRAG engine
│   │   ├── __init__.py
│   │   ├── corpus_selector.py       # Public-only 13-doc selection & rationale
│   │   ├── entity_extractor.py      # 9-type entity extraction & Saw Pipes disambiguation
│   │   ├── relationship_extractor.py # 8-type provenance-verified edges + rejected log
│   │   ├── knowledge_graph.py       # NetworkX MultiDiGraph build/save/load/stats
│   │   ├── graph_queries.py         # 6 traceable legal graph query functions
│   │   ├── graphrag_engine.py       # Filter-safe integration w/ Stage 03 HybridRetriever
│   │   └── graph_visualizer.py      # Zero-extra-dep Pillow PNG + vector SVG renderer
│   │
│   ├── reranker/                    # [Stage 05] Supervised cross-encoder reranker & ablation
│   │   ├── __init__.py
│   │   ├── leakage_guard.py         # Blocks non-train, Kailash Nath & 80-char ref quotes
│   │   ├── dataset_builder.py       # 70-pair dataset + manual_review_sheet.csv exporter
│   │   ├── cross_encoder_reranker.py # Full-weight fine-tuning (pairwise vs BCE) & inference
│   │   └── reranker_evaluator.py    # Frozen 20-pool evaluator (Recall@5 & MRR@5)
│   │
│   ├── legal_review/                # [Planned Stage 06] Dynamic comparison & claim verification
│   │   └── __init__.py
│   │
│   ├── meetings/                    # [Planned Stage 07] Contextual 12-class model & Client A minutes
│   │   └── __init__.py
│   │
│   └── evaluation/                  # [Stage 03+] Unified benchmark & scoring runners
│       ├── __init__.py
│       └── retrieval_evaluator.py   # Q01-Q10 BM25/Dense/Hybrid eval & frozen 20-pools
│
├── app/                             # [Planned Stage 09] Minimal local Streamlit UI
│   └── .gitkeep
│
├── scripts/
│   ├── run_stage02.py               # [Stage 02] Reproducible Stage 02 ingestion/registry runner
│   ├── run_ocr_verification.py      # [Stage 02] Tesseract OCR & CER quality verification runner
│   ├── run_stage03.py               # [Stage 03] Full-corpus index builder & Q01-Q10 evaluator
│   ├── run_stage04.py               # [Stage 04] Public GraphRAG builder, Q09 eval & visualizer
│   └── run_stage05.py               # [Stage 05] Reranker dataset, ablation, freeze & eval
│
├── tests/                           # Automated verification suite (61 tests)
│   ├── conftest.py                  # [Stage 01/02] sys.path + Windows FAISS preload guard
│   ├── test_data_integrity.py       # [Stage 01] Checksums, 244/1M corpus, 80/10/10 meetings
│   ├── test_smoke.py                # [Stage 01] Independent library & PDF metric smoke tests
│   ├── test_ingestion.py            # [Stage 02] PDF discovery, page boundaries, Unicode/ligature, CMap
│   ├── test_ocr.py                  # [Stage 02] Live OCR, provenance, DB persistence, CER & failures
│   ├── test_registry.py             # [Stage 02] Hindi duplicate alias, v1/v2 revision, conflicts
│   ├── test_security.py             # [Stage 02] Client A/B isolation & audit log
│   ├── test_chunking.py             # [Stage 02] Deterministic chunk & NER exact offsets
│   ├── test_retrieval.py            # [Stage 03] Full corpus, BM25, FAISS, RRF, filters, Q01-Q10
│   ├── test_graphrag.py             # [Stage 04] Public-only, disambiguation, MultiDiGraph, Q09 & privacy
│   └── test_reranker.py             # [Stage 05] Dataset, anti-leakage, ckpts, pools & metrics
│
└── artifacts/                       # Generated runtime/model/eval outputs (never modifies data)
    ├── vaidh.db                     # [Stage 02] SQLite database (native + separate ocr_results)
    ├── stage02/
    │   ├── stage02_summary.json
    │   ├── extracted_pages_metadata.json
    │   └── ocr_quality_report.json
    ├── stage03/
    │   ├── corpus_integrity.json
    │   ├── chunking_stats.json
    │   ├── retrieval_chunks.jsonl
    │   ├── bm25_index.pkl
    │   ├── dense_index/             # faiss.index, vector_metadata.json, dense_build_stats.json
    │   ├── retrieval_metrics.json
    │   ├── hybrid_candidate_pools_q01_q10.jsonl
    │   └── sample_evidence_answers.json
    └── stage04/
        ├── graph_corpus_selection.json
        ├── graph_entities.json
        ├── graph_relationships.json
        ├── graph_statistics.json
        ├── legal_knowledge_graph.{graphml, json, png, svg}
        ├── sample_graph_queries.json
        └── q09_and_graphrag_eval.json
```

---

## Naming Alignment Note (Stage 00 → Stage 01)
Two planned package names were aligned to match Stage 01 requirements:
- `vaidh/graph/` → `vaidh/graphrag/`
- `vaidh/evidence/` → `vaidh/legal_review/`
- `vaidh/config.py` → `configs/settings.py`
