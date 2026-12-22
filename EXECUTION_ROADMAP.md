# VAIDH — Sequential Execution Roadmap

**Stage:** 00 Completed (Audit & Blueprint)  
**Target Deadline:** **25 December 2026, 11:00 AM IST** (~4 days 22 hours from 20 Dec 2026 12:51 IST)  
**Total Estimated Engineering & Packaging Effort:** ~26–34 focused hours (split cleanly into sequential verified stages).

---

## Execution Order Overview

```mermaid
flowchart LR
    S0["S00: Audit & Blueprint (DONE)"] --> S1["S01: Env & Skeleton"]
    S1 --> S2["S02: Task 1 Ingestion & OCR"]
    S2 --> S3["S03: Task 2.1 Search & Cited QA"]
    S3 --> S4["S04: Task 2.2 GraphRAG"]
    S3 --> S5["S05: Task 3 Reranker & Ablation"]
    S1 --> S6["S06: Task 4.1 Evidence & Claims"]
    S1 --> S7["S07: Task 4.2 Meeting Model & Minutes"]
    S4 --> S8["S08: Task 5 Isolation, Opt & Bench"]
    S5 --> S8
    S6 --> S8
    S7 --> S8
    S8 --> S9["S09: Streamlit UI Integration"]
    S9 --> S10["S10: Final QA, Report, Video & Submit"]
```

*(Note: Stages 06 and 07 depend only on Stage 01/02 outputs, so Task 4.2 GPU training can run in parallel on free Colab while coding local retrieval/evidence modules!)*

---

## Stage-by-Stage Plan

### Stage 01 — Environment Setup, Skeleton & Integrity Tests
- **Estimated Time:** 1.5–2 hours (CPU)
- **Input:** Approved Stage 00 blueprint, `Applied_AI_Student_Pack` (read-only).
- **Tasks:**
  1. Set up clean virtual environment (`.venv`; try Python 3.14 first, fallback to Python 3.11/3.12 if any wheel fails).
  2. Install pinned free dependencies (`streamlit`, `pymupdf`, `pytesseract`, `Pillow`, `rank-bm25`, `sentence-transformers`, `faiss-cpu`, `networkx`, `transformers`, `torch`, `scikit-learn`, `pandas`, `numpy`, `psutil`, `pytest`).
  3. Install Windows Tesseract OCR binary + `eng` & `hin` tessdata packs; verify `tesseract --list-langs`.
  4. Scaffold `vaidh/`, `scripts/`, `app/`, `tests/`, `artifacts/` from `PROJECT_STRUCTURE.md`.
  5. Implement `vaidh/config.py`, `vaidh/storage/db.py`, `vaidh/security/access_control.py`, `vaidh/utils/errors.py`, `vaidh/utils/diagnostics.py`, `vaidh/evaluation/metrics.py` (with unit tests matching PDF pp.10–11 worked examples).
- **Output:** Working `.venv`, `requirements.txt`, passing `test_data_integrity.py` (132 checksums, 244 docs/1M words, 4,546 span offsets) and `test_metrics.py`.
- **Dependencies:** Stage 00.
- **Test Requirements:** `pytest tests/test_data_integrity.py tests/test_metrics.py` passes 100%.
- **Completion Criteria:** All core imports succeed, Tesseract lists `eng` and `hin`, SQLite initializes cleanly, metric functions match PDF worked examples to 4 decimal places.

---

### Stage 02 — Task 1: Document Processing, Deduplication, NER & Chunking
- **Estimated Time:** 2.5–3.5 hours (CPU)
- **Input:** `data/required_inputs.json`, 4 `raw_pdfs` target pages, 5 `matters` PDFs, `documents.jsonl`, `ocr_ground_truth.jsonl`.
- **Tasks:**
  1. Build `pdf_extractor.py` (1-based physical viewer page extraction + PNG preview render) and `ocr_engine.py` (Tesseract `eng`/`hin` + corruption detector & fallback).
  2. Build `ner.py` (exact-offset regex/rule NER for amounts, dates, law refs, invoice IDs, names).
  3. Build `registry.py` (SHA-256 duplicate check for Hindi duplicate PDF, `v1`/`v2` version switch, immutable `citation_anchors`).
  4. Build `chunker.py` for full 244-doc / 1M-word corpus without recleaning; map statutory offsets to physical PDF pages via `page_map`.
  5. Build `ocr_eval.py` computing raw + normalized CER on the 2 synthetic scans (`n=2`), plus negation/amount checks.
- **Output:** `artifacts/vaidh.db`, `artifacts/extracted/pages.jsonl`, `entities.jsonl`, `artifacts/chunks/corpus_chunks.jsonl`, `coverage.json`, `artifacts/eval/ocr_metrics.json`.
- **Dependencies:** Stage 01.
- **Test Requirements:** `test_ingestion_dedup.py` verifies: (a) exactly 4 public pages + 5 client PDFs processed; (b) Hindi duplicate SHA-256 match `99f550c8...74e`; (c) 244 docs / 1,000,000 words chunked with 100% exact offset slice equality; (d) `response_v1` link remains intact after `v2` activation; (e) `"not"`/`"नहीं"`/`80,000`/`4,80,000` verified on scans.
- **Completion Criteria:** Script `scripts/01_ingest_and_chunk.py` executes cleanly end-to-end; OCR CER report saved with limitation note.

---

### Stage 03 — Task 2 (Part 1): Full-Corpus Sparse, Dense, Hybrid Search & Cited Answers
- **Estimated Time:** 3–4 hours (CPU; embedding build ~2–8 min once)
- **Input:** `corpus_chunks.jsonl`, `data/evaluation/retrieval_queries.jsonl`, `retrieval_reference_passages.jsonl`, `matter-a/petition.pdf`.
- **Tasks:**
  1. Build `filters.py` (strict `court`, `decision_date_to`, `document_type`; `null` safe for Q09).
  2. Build `sparse.py` (`BM25Okapi`), `dense.py` (`BAAI/bge-small-en-v1.5` + `faiss-cpu IndexFlatIP`), and `hybrid.py` (RRF `k=60`).
  3. Build `index_builder.py` asserting 244 docs / 1M words coverage in both Sparse and Dense indexes.
  4. Build `petition_query.py` deriving fixed Q10 question dynamically from `petition.pdf`.
  5. Build `answer_builder.py` (3–5 sentence cited extractive answer + opposing/limiting evidence + abstention threshold).
  6. Run `retrieval_eval.py` across Q01–Q10; freeze `candidate_pools_q01_q10.jsonl` (max 20 Hybrid candidates per query) for Stage 05.
- **Output:** `artifacts/indexes/bm25.pkl`, `faiss.index`, `coverage.json`, `q10_derived_query.json`, `task2_retrieval_scores.json`, `filter_audit.json`, `candidate_pools_q01_q10.jsonl`.
- **Dependencies:** Stage 02.
- **Test Requirements:** `test_retrieval_filters.py` verifies 244-doc / 1M-word coverage, 102 post-2005 docs excluded under `2005-12-31`, Q09 retains `statute-contract-extract`, and out-of-scope query triggers abstention.
- **Completion Criteria:** Script `02_build_indexes.py` + Task 2 part of `04_eval_task2.py` reproducible; Q01–Q10 score table (Recall@5 + MRR@5) saved.

---

### Stage 04 — Task 2 (Part 2): Small GraphRAG Experiment
- **Estimated Time:** 2–3 hours (CPU)
- **Input:** `documents.jsonl`, `retrieval_reference_passages.jsonl`, Stage 03 retrieval outputs.
- **Tasks:**
  1. Select one fixed set of 10–15 public corpus records covering **Q09** + 2 additional cases (e.g., **Q01** and **Q03**); record IDs in `subgraph_config.json`.
  2. Build `relation_extractor.py` with entity disambiguation & mandatory exact supporting passages per edge.
  3. Build `graph_builder.py` (`NetworkX MultiDiGraph`) exporting `legal_graph.graphml` & `graph_edges.jsonl`.
  4. Build `graph_retriever.py` (filter-safe 1–2 hop path tracer, fusion, unsuccessful-hop logger).
  5. Run `graph_eval.py` (Graph OFF vs ON on the 3 chosen cases) + generate `graph_answer_comparison.json` using the **same** `answer_builder.py`.
- **Output:** `artifacts/graph/*`, `artifacts/eval/graph_ablation_scores.json`, `graph_answer_comparison.json`.
- **Dependencies:** Stage 03.
- **Test Requirements:** `test_graph_constraints.py` verifies `10 <= doc_count <= 15`, ≥1 statutory extract, zero private docs, 100% edge offset validity, and zero filter bypasses.
- **Completion Criteria:** Reproducible `03_build_graph.py` + Graph OFF vs ON table + documented examined path and unsuccessful hop.

---

### Stage 05 — Task 3: Reranker Dataset Curation, Training, Ablation & Public Eval
- **Estimated Time:** 4–5 hours (CPU; optional Colab GPU speeds cross-encoder fine-tuning)
- **Input:** `documents.jsonl`, `splits.jsonl` (`train` only), `retrieval_reference_passages.jsonl`, frozen `candidate_pools_q01_q10.jsonl`.
- **Tasks:**
  1. Build `leakage_guard.py` (blocks `dev`/`public_eval`/`shared_public_reference`, `sc-a2ed0c333c005b26`, and any 80-char normalized substring overlap with public references).
  2. Build `build_dataset.py` to propose/verify **60–80 unique checked pairs** across **15–20 distinct questions** from **≥10 `train` case families** (hard negatives + positives + written `reason`s).
  3. Manually review every curated pair against exact source text context; split complete families into `train_pairs.jsonl` and `val_pairs.jsonl` (≥4 val questions from ≥3 families).
  4. Implement `modeling.py`, `train_reranker.py`, `run_ablation.py` (single-factor ablation: e.g., Config A hard negatives vs Config B random negatives). Select preferred config on **validation MRR@5**; retrain both on all training pairs and freeze both checkpoints.
  5. Run `score_pools.py` and `reranker_eval.py` over the exact frozen ≤20 Hybrid pools for Q01–Q10, reporting **both Recall@5 and MRR@5** (doc + passage level).
- **Output:** `checked_pairs.jsonl`, `leakage_report.json`, `model_a/`, `model_b/`, `ablation_summary.json`, `reranked_predictions.jsonl`, `task3_reranker_scores.json`.
- **Dependencies:** Stage 03.
- **Test Requirements:** `test_reranker_leakage.py` proves zero overlap with `public_eval`, `sc-a2ed0c333c005b26`, and held-out val families; asserts identical candidate pools (`≤20`) across Hybrid/A/B.
- **Completion Criteria:** Script `05_train_rerankers.py` produces full ablation logs, frozen checkpoints, and Q01–Q10 per-query + average score tables.

---

### Stage 06 — Task 4 (Part 1): Dynamic Evidence Comparison & Claim Verification
- **Estimated Time:** 2.5–3 hours (CPU)
- **Input:** `matter-a` & `matter-b` extracted PDF texts, `data/references/claim_checks.jsonl` & `review_example.json` (scoring only).
- **Tasks:**
  1. Build `payment_extractor.py` (dynamic regex/rule extraction; explicit missing-date handling; zero reference imports).
  2. Build `account_comparator.py` (3-field side-by-side comparison, conflict flags, party-assertion badges).
  3. Build `claim_checker.py` (access-control gate, authority gate, attribution gate, negation gate, numeric/date consistency gate, `needs review` fallback).
  4. Build `claim_eval.py` scoring all 9 cases `C01–C09` (reporting Accuracy, False Acceptance Rate, supported accepted `X/3`, decision counts, and C03/C04 counterfactual).
- **Output:** `artifacts/eval/comparison_validation.json`, `counterfactual_c03_c04.json`, `claim_check_scores.json`, `claim_check_results.jsonl`.
- **Dependencies:** Stage 02.
- **Test Requirements:** `test_evidence_claims.py` verifies dynamic extraction matches `review_example.json`, unseen synthetic invoice test passes, C03=`supported` & C04=`unsupported`, C07 rejects with zero Client B text leaked, static check confirms zero reference imports in runtime modules.
- **Completion Criteria:** All 9 claims scored cleanly with reasons and zero leaks.

---

### Stage 07 — Task 4 (Part 2): Contextual Meeting Role Classifier & Client A Minutes
- **Estimated Time:** 3–4 hours active engineering + ~15–35 min CPU training (or ~3 min on free Colab T4 GPU)
- **Input:** `data/meetings/train.jsonl` (80/3,893), `dev.jsonl` (10/316), `public_eval.jsonl` (10/337), `label_schema.json`, `*.txt` transcripts.
- **Tasks:**
  1. Build `dataset.py` loading full `.txt` context via `source_file`, building fixed context windows around each supplied span, stripping forbidden meta fields (`origin`, `original_turn_id`, `split`, `label`).
  2. Build `train_classifier.py` (fine-tune `distilbert-base-uncased` + 12-label head, class weights, tune epochs/lr strictly on `dev.jsonl` macro-F1). Save both initial (un-fine-tuned) state and fine-tuned checkpoint.
  3. Build `meeting_eval.py` comparing initial vs fine-tuned on all 337 `public_eval` spans with identical architecture/mapping/spans/context, computing 12-class macro-F1 + per-class P/R/F1/support (`zero_division=0`).
  4. Build `minutes_generator.py` turning predicted roles of `client_a_meeting.txt` into structured source-linked minutes (preserving `"not stated"`, revised decisions, non-authorised proposals M10–M11, missing deadline M12).
- **Output:** `artifacts/meetings/initial_model/`, `finetuned_model/`, `train_log.jsonl`, `client_a_minutes.json`, `artifacts/eval/meeting_eval_initial.json`, `meeting_eval_finetuned.json`, `meeting_predictions.jsonl`.
- **Dependencies:** Stage 01 (can run in parallel with Stages 03–06!).
- **Test Requirements:** `test_meeting_pipeline.py` verifies forbidden metadata dropped, 12-label IDs exact, `public_eval` untouched during tuning, and Client A minutes preserve M09 unassigned/no-deadline and M11 non-authorised letter.
- **Completion Criteria:** Initial vs fine-tuned macro-F1 + 12-class table saved; Client A minutes generated strictly from predicted roles.

---

### Stage 08 — Task 5: Client Isolation, Optimization, Failure Handling & Benchmarks
- **Estimated Time:** 2–3 hours (CPU)
- **Input:** Outputs of Stages 02–07, `data/scenario_checks.json`.
- **Tasks:**
  1. Implement client/version-scoped cache (`vaidh/storage/cache.py`).
  2. Write `perf_benchmark.py` measuring **before** (cold uncached full-corpus search on Q01–Q10) vs **after** (one specific change: e.g., persisted index + scoped query-embedding cache or optimized BM25 lookup) — mean & median ms, peak RAM (MiB via `psutil`), run count, hardware info, quality parity check.
  3. Verify all 5 `scenario_checks.json` scenarios end-to-end (`duplicate`, `revision`, `scope-a`, `scope-b` incl. `A-CEDAR-741` & meeting privacy, `failure`).
  4. Implement `scripts/reset_demo.py` to restore initial `v1` demo state cleanly.
- **Output:** `artifacts/eval/task5_perf_before_after.json`, `isolation_test_log.json`, `revision_test_log.json`, `artifacts/logs/diagnostics.jsonl`.
- **Dependencies:** Stages 02–07.
- **Test Requirements:** `pytest tests/test_isolation_scenarios.py` passes all 5 scenario checks.
- **Completion Criteria:** Before/after benchmark table + structured failure trace + full isolation verified.

---

### Stage 09 — Minimal Unified Streamlit UI Integration
- **Estimated Time:** 4–5 hours (CPU)
- **Input:** All `vaidh/` modules and `artifacts/` outputs.
- **Tasks:**
  1. Build `app/streamlit_app.py` with persistent sidebar controls (`Active Client: matter-a / matter-b`, `Client A Reply Version: v1 / v2`, `Reset Demo State`).
  2. Wire all 7 views (`ingestion_view`, `search_view`, `graph_view`, `reranker_view`, `evidence_view`, `minutes_view`, `dependability_view`) plus shared `source_viewer.py` (opens physical PDF page PNG or exact judgment text offset with superseded warning banner).
  3. Ensure Client A's meeting/minutes vanish completely when switching to Client B (`matter-b`).
  4. Smoke-test every single tab, button, filter, citation click, and failure simulation live.
- **Output:** Fully running local Streamlit application (`streamlit run app/streamlit_app.py`).
- **Dependencies:** Stages 02–08.
- **Test Requirements:** Manual click-through checklist covering all 5 demo video highlights on PDF p.12.
- **Completion Criteria:** Zero unhandled exceptions; every UI claim opens its source; all saved metrics/models render live.

---

### Stage 10 — Documentation, Technical Report, Clean-Copy QA, Video & Submission
- **Estimated Time:** 4–6 hours (final buffer well ahead of **25 Dec 2026 11:00 AM IST**)
- **Input:** Verified running app, all `artifacts/eval/*`, logs, checkpoints.
- **Tasks:**
  1. Write comprehensive `README.md` (install, run, hardware, `VAIDH_DATA_ROOT`, index build, loading/reproducing both rerankers & meeting model, eval/ablation rerun, reset, download/prep times, AI/library disclosures, unfinished work).
  2. Write `TECHNICAL_REPORT.md` → export to **≤2-page PDF** (including Task 5 scaling/GPU analysis!).
  3. Package `VAIDH_Code_Submission.zip` (exclude `.venv`, `__pycache__`, secrets, unnecessary temp PNGs) and test extraction + startup from a **fresh folder copy**.
  4. Record **3–4 minute demo video** covering the 5 required highlight points (PDF p.12).
  5. Prepare **10 handwritten answers** (2–4 lines each citing exact file/function + artifact ID/row/log/prediction from actual final runs!) and scan into one PDF.
  6. Upload 3 files (Code ZIP, Video, Handwritten PDF), verify incognito/private browser download access, submit Google Form, save confirmation.
- **Completion Criteria:** All 3 submission links verified accessible and Google Form confirmation saved before `2026-12-25 11:00 AM IST`.

---

## Suggested Calendar Schedule (20–25 Dec 2026)

| Date | Planned Stages | Target Milestone |
| --- | --- | --- |
| **20 Dec (Day 1)** | Stage 00 (done) → Stage 01 → Stage 02 | Clean env, Tesseract OCR ready, Task 1 & chunks complete |
| **21 Dec (Day 2)** | Stage 03 → Stage 04 → kick off Stage 07 (Colab GPU) | Full 244-doc search + GraphRAG + Meeting model checkpoint |
| **22 Dec (Day 3)** | Stage 05 → Stage 06 | Reranker dataset/ablation/eval + dynamic comparison & C01–C09 |
| **23 Dec (Day 4)** | Stage 07 minutes/eval → Stage 08 → Stage 09 | Full isolation/perf checks + integrated Streamlit UI |
| **24 Dec (Day 5)** | Stage 10 (README, ≤2-p report, clean-copy QA, video, handwritten PDF) | Upload & verify all 3 links by evening |
| **25 Dec (Morning)** | Final buffer check only (no code edits) | Confirm submission well before **11:00 AM IST** |
