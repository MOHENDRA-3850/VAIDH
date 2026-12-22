# VAIDH — Stage 03 Report
## Full Corpus Legal Retrieval Engine (BM25 + Dense + Hybrid RRF + Q01–Q10 Evaluation)

**Generated:** 2026-12-20  
**Environment:** `.venv` (`Python 3.12.1`, `rank-bm25 0.2.2`, `sentence-transformers 6.3.0`, `faiss-cpu 1.16.1`, `torch 2.16.0+cpu`, CPU-only, `batch_size=8`)  
**Overall Stage 03 Status:** **`COMPLETED`** — Full 244-doc / 1,000,000-word corpus indexed across BM25, Dense (`BAAI/bge-small-en-v1.5`, 384-d), and Hybrid RRF (`k=60`); Q01–Q10 evaluated; frozen top-20 Hybrid candidate pools exported for Stage 05; evidence-grounded answer builder verified; **`49/49`** tests passed. **Stage 04 (GraphRAG) has NOT been started.**

---

## 1. Corpus Integrity & Full-Index Coverage (`artifacts/stage03/corpus_integrity.json`)

| Metric | Verified Value |
| --- | --- |
| **Corpus records loaded** | **`244`** (`241` judgments + `3` statutory extracts; `241` unique `case_family_id`s) |
| **Exact word count** (`len(text.split())`) | **`1,000,000`** (`995,065` judgment words + `4,935` statute words) |
| **Splits** | `train`: `201` · `dev`: `30` · `public_eval`: `10` · `shared_public_reference`: `3` |
| **Integrity errors** | `0` duplicate IDs · `0` empty docs · `0` missing splits · `0` SHA-256 mismatches · `0` word-count mismatches · `0` private client records |
| **Missing metadata** | `3` statutes have `court=None`, `decision_date=None` (retained on `Q09` where filters are `None`) |
| **Judgment date range** | `1951-12-14` to `2025-05-30` |
| **Retrieval chunks created** | **`6,219`** unique deterministic chunks covering **`244/244`** docs (`min=2`, `mean=231.96`, `max=300` words) |
| **BM25 index** | **`244`** records / **`6,219`** chunks (`artifacts/stage03/bm25_index.pkl`, built in **`1.61s`**) |
| **Dense embedding model** | **`BAAI/bge-small-en-v1.5`** (downloaded to local HF cache via HTTPS, **`dim=384`**, L2-normalized cosine) |
| **FAISS vectors indexed** | **`6,219`** (`IndexFlatIP`, deterministic `vector_id 0..6218` → chunk metadata map) |
| **Hybrid fusion** | Reciprocal Rank Fusion (`rrf_k=60`, `candidate_pool=100` each, overlap dedup `>= 0.65`) reusing both full indexes |

### Chunking Settings & Trade-offs
- **Config:** `target_words=220`, `max_words=300`, `overlap_words=45`, paragraph/sentence-aware, exact zero-based Unicode offsets preserved untouched.
- **Trade-off:** `220–300` legal words (~`300–420` WordPiece tokens) fit comfortably inside `BAAI/bge-small-en-v1.5`'s 512-token limit without silent truncation, while `45`-word overlap protects legal holdings crossing boundaries.

---

## 2. Model Download, Runtime & Memory Telemetry

- **Model download status:** `BAAI/bge-small-en-v1.5` **downloaded cleanly** into `C:\Users\mohen\.cache\huggingface\hub\models--BAAI--bge-small-en-v1.5` (`HF_HUB_DISABLE_XET=1` avoided an initial Windows `hf_xet` stall; full model weights cached locally for offline execution).
- **Chunking time:** `0.54s`
- **BM25 build time:** `1.61s` (`338.8 MiB` RSS)
- **Dense embedding time (CPU, `batch_size=8`):** **`1,186.45s`** (~19.8 min) across `6,219` chunks
- **Total Stage 03 pipeline runtime (incl. Q01–Q10 eval):** **`1,191.21s`** (~19.9 min; Q01–Q10 evaluation + sample answers took **`~3s`**)
- **Process RAM (RSS, `psutil`):** Start **`338.76 MiB`** · Peak **`829.13 MiB`** · End **`615.52 MiB`** (steady **`~320–818 MiB`** throughout; safe under low free RAM!)
- **BGE query instruction:** `"Represent this sentence for searching relevant passages: "` (passages embedded raw).

---

## 3. Aggregate Q01–Q10 Retrieval Metrics (`artifacts/stage03/retrieval_metrics.json`)

**Fixed Evaluation Rules (declared before comparison):**
- **Document-level @5:** Exact `document_id` match; deduplicate ranked `document_id`s before taking top 5.
- **Passage-level @5:** Exact `document_id` + `doc_text_sha256` + character overlap **`>= 0.30`** of the reference span length; each reference counted at most once.
- **No tuning on `public_eval` labels.** Official queries preserved verbatim; **Q10** dynamically derived once from `matter-a/petition.pdf`:  
  *"Under Indian law, whether a disputed no-dues certificate prevents further payment claims or arbitration. Include material supporting and limiting further claims after a disputed full-and-final settlement."*

| Method | Doc Recall@5 | Doc MRR@5 | Passage Recall@5 | Passage MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| **BM25 (`BM25Okapi`)** | **`1.0000`** | `0.7750` | **`0.7000`** | `0.3650` |
| **Dense (`BAAI/bge-small-en-v1.5` + FAISS)** | **`1.0000`** | **`0.8667`** | `0.5000` | `0.3833` |
| **Hybrid (`RRF k=60`)** | **`1.0000`** | `0.8167` | `0.6000` | **`0.4033`** |

**Key Takeaway:** All three methods achieved `100%` document-level Recall@5 across the full 1M-word corpus. Dense excels at ranking the right **document** #1 (`Doc MRR@5 = 0.8667`), BM25 excels at exact **passage** recall (`Passage Recall@5 = 0.7000`), and **Hybrid RRF beats both on Passage MRR@5 (`0.4033`)**.

---

## 4. Per-Question Q01–Q10 Results

| Query | Active Filters | Gold Doc ID(s) | BM25 Top-1 (Doc / pMRR / DocMRR) | Dense Top-1 (Doc / pMRR / DocMRR) | Hybrid RRF Top-1 (Doc / pMRR / DocMRR) |
| --- | --- | --- | --- | --- | --- |
| **Q01** | `SC`, `<=2005-12-31` | `sc-796c056cd27c4167` | `sc-2438a5933b0f5db1` (`pR=1.0`, `pMRR=0.25`, `dMRR=0.50`) | `sc-26aa2adfaf277f30` (`pR=0.0`, `pMRR=0.00`, `dMRR=0.33`) | `sc-2438a5933b0f5db1` (`pR=0.0`, `pMRR=0.00`, `dMRR=0.33`) |
| **Q02** | `SC`, `<=2005-12-31` | `sc-7e4e483983b04ca5` | `sc-26aa2adfaf277f30` (`pR=1.0`, `pMRR=0.20`, `dMRR=0.25`) | `sc-2438a5933b0f5db1` (`pR=0.0`, `pMRR=0.00`, `dMRR=0.33`) | `sc-2438a5933b0f5db1` (`pR=0.0`, `pMRR=0.00`, `dMRR=0.33`) |
| **Q03** | `SC`, `<=2005-12-31` | `sc-2438a5933b0f5db1` | `sc-2438a5933b0f5db1` (`pR=1.0`, `pMRR=1.00`, `dMRR=1.00`) | `sc-2438a5933b0f5db1` (`pR=1.0`, `pMRR=1.00`, `dMRR=1.00`) | `sc-2438a5933b0f5db1` (`pR=1.0`, `pMRR=1.00`, `dMRR=1.00`) |
| **Q04** | `SC` | `sc-efbf193a24e75f12` | `sc-ab2a746e4d3deaf9` (`pR=1.0`, `pMRR=0.20`, `dMRR=0.50`) | `sc-efbf193a24e75f12` (`pR=0.0`, `pMRR=0.00`, `dMRR=1.00`) | `sc-efbf193a24e75f12` (`pR=1.0`, `pMRR=0.20`, `dMRR=1.00`) |
| **Q05** | `SC`, `<=2005-12-31` | `sc-4c4284c9c3e39208` | `sc-d49d61fc4803b680` (`pR=1.0`, `pMRR=0.50`, `dMRR=0.50`) | `sc-4c4284c9c3e39208` (`pR=1.0`, `pMRR=1.00`, `dMRR=1.00`) | `sc-d49d61fc4803b680` (`pR=1.0`, `pMRR=0.50`, `dMRR=0.50`) |
| **Q06** | `SC` | `sc-abaf0e20b5b849c1` | `sc-abaf0e20b5b849c1` (`pR=0.0`, `pMRR=0.00`, `dMRR=1.00`) | `sc-abaf0e20b5b849c1` (`pR=0.0`, `pMRR=0.00`, `dMRR=1.00`) | `sc-abaf0e20b5b849c1` (`pR=0.0`, `pMRR=0.00`, `dMRR=1.00`) |
| **Q07** | `SC`, `<=2005-12-31` | `sc-8fcec41b4f558d04` | `sc-8fcec41b4f558d04` (`pR=1.0`, `pMRR=0.50`, `dMRR=1.00`) | `sc-8fcec41b4f558d04` (`pR=1.0`, `pMRR=1.00`, `dMRR=1.00`) | `sc-8fcec41b4f558d04` (`pR=1.0`, `pMRR=1.00`, `dMRR=1.00`) |
| **Q08** | `SC`, `<=2005-12-31` | `sc-cda23a965265eca6` | `sc-cda23a965265eca6` (`pR=0.0`, `pMRR=0.00`, `dMRR=1.00`) | `sc-cda23a965265eca6` (`pR=1.0`, `pMRR=0.33`, `dMRR=1.00`) | `sc-cda23a965265eca6` (`pR=1.0`, `pMRR=0.33`, `dMRR=1.00`) |
| **Q09** | `statutory_extract` | `statute-contract-extract` | `statute-contract-extract` (`pR=1.0`, `pMRR=1.00`, `dMRR=1.00`) | `statute-contract-extract` (`pR=1.0`, `pMRR=0.50`, `dMRR=1.00`) | `statute-contract-extract` (`pR=1.0`, `pMRR=1.00`, `dMRR=1.00`) |
| **Q10** | `SC` | `sc-ab2a746e4d3deaf9`, `sc-efbf193a24e75f12` | `sc-ab2a746e4d3deaf9` (`pR=0.0`, `pMRR=0.00`, `dMRR=1.00`) | `sc-ab2a746e4d3deaf9` (`pR=0.0`, `pMRR=0.00`, `dMRR=1.00`) | `sc-ab2a746e4d3deaf9` (`pR=0.0`, `pMRR=0.00`, `dMRR=1.00`) |

*(Full top-5 chunk IDs, offsets, scores, and BM25/Dense ranks for every query are stored in `artifacts/stage03/retrieval_metrics.json`. Frozen top-20 Hybrid pools saved to `artifacts/stage03/hybrid_candidate_pools_q01_q10.jsonl`.)*

---

## 5. Evidence-Grounded Answer Verification (`artifacts/stage03/sample_evidence_answers.json`)

| Query | Status | Cited Statements | Limiting/Qualifying Evidence Surfaced? |
| --- | --- | ---: | --- |
| **Q01** | `grounded_extract` | `5` | `True` |
| **Q09** | `grounded_extract` | `5` | `True` |
| **Q10** | `grounded_extract` | `5` | `True` |
| **OUT_OF_SCOPE_TEST** (`solar power ... Mars law`) | **`insufficient_evidence`** | **`0`** | `False` (clean honest abstention!) |

---

## 6. Documented Limitations & Leakage Disclosure

1. **Stage 00 Cross-Split Quotation Warning (NOT hidden or removed):** Training judgment `sc-a2ed0c333c005b26` (*M/S. Kailash Nath Associates vs Delhi Development Authority & Anr*, decided 2015) mentions *Fateh Chand*, *Maula Bux*, and *Saw Pipes* and contains verbatim 120+ char prefixes matching Q02 and Q03 reference passages. In Stage 03, no retrieval weights were trained or tuned on `public_eval` labels, and date filters (`<=2005-12-31`) also excluded `sc-a2ed0c333c005b26` on Q01–Q03/Q05/Q07/Q08. Stage 05 reranker training MUST blacklist this document explicitly via `leakage_guard.py`.
2. **Duplicate Case Family in `public_eval`:** `family-0c1ed13a09bc2452` holds two *Maula Bux* records (`sc-26aa2adfaf277f30` and `sc-7e4e483983b04ca5`); only `sc-7e4e483983b04ca5` is listed in Q02's reference passages, causing BM25/Dense top-1 hits on `sc-26aa2adfaf277f30` to count as misses on Q02.
3. **Non-Exhaustive Reference Passages:** Supplied gold passages are known positive anchors, not an exhaustive judgment inventory (affecting Q06/Q10 passage recall where the right document ranked #1).
4. **Long-Judgment Passage Dilution (Q06, Q10):** Both *Nortel Networks* (`9,285` words) and *Boghara Polyfab* (`11,098` words) ranked #1 at the document level across all three retrievers, while the exact reference paragraph sat outside the top-5 chunks — prime motivation for Stage 05 cross-encoder reranking over the frozen top-20 Hybrid pools.

---

## 7. Full Test Suite Results (`logs/stage03_pytest.log`)

- **Command:** `.\.venv\Scripts\python.exe -m pytest -v --tb=short`
- **Result:** **`49 passed in 42.22s`** (`PYTEST_EXIT=0`, 0 failures, 0 warnings).
  - Stage 01: `test_data_integrity.py` (5/5), `test_smoke.py` (10/10)
  - Stage 02: `test_ingestion.py` (7/7), `test_ocr.py` (7/7), `test_registry.py` (3/3), `test_security.py` (4/4), `test_chunking.py` (3/3)
  - Stage 03: `test_retrieval.py` (**10/10** — corpus load/count/words, chunk determinism/offsets, legal tokenizer, BM25 + filters, client isolation, Hybrid RRF + dedup, missing-model error handling, answer provenance/abstention, persisted FAISS/BM25/metrics integrity, Q10 derivation & scoring math).

---

## 8. Deliverables Created
- **Code:** `vaidh/retrieval/{filters.py, corpus_loader.py, retrieval_chunker.py, bm25_retriever.py, dense_retriever.py, hybrid_retriever.py, evidence_answer.py}`, `vaidh/evaluation/retrieval_evaluator.py`, `scripts/run_stage03.py`
- **Tests:** `tests/test_retrieval.py`
- **Artifacts (`artifacts/stage03/`):** `corpus_integrity.json`, `chunking_stats.json`, `retrieval_chunks.jsonl`, `bm25_index.pkl`, `dense_index/{faiss.index, vector_metadata.json, dense_build_stats.json}`, `retrieval_metrics.json`, `hybrid_candidate_pools_q01_q10.jsonl`, `sample_evidence_answers.json`
- **Logs:** `logs/stage03.jsonl`, `logs/stage03_pytest.log`
- **Docs:** `STAGE03_REPORT.md`, updated `PROJECT_STRUCTURE.md` & `REQUIREMENT_TRACEABILITY.md`

**Stage 04 (GraphRAG), Stage 05 (Reranker), and Stage 07 (Meeting fine-tuning) have NOT been started.** Ready for technical review.
