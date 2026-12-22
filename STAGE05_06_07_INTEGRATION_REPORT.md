# VAIDH — Stage 05 Audit + Stage 06 + Stage 07 Integration Report

**Date:** 2026-12-20  
**Scope Executed (in order):**
1. Stage 05 — Final Read-Only Audit (`STAGE05_FINAL_AUDIT.md`)
2. Stage 06 — Task 4.1 Legal Evidence Comparison & Claim Verification (`STAGE06_REPORT.md`)
3. Stage 07 — Task 4.2 Meeting Semantic-Role Model Fine-Tuning, Evaluation & Client A Minutes (`STAGE07_REPORT.md`)  
**Stages 08, 09, 10:** **NOT STARTED** *(do not claim assignment is fully complete until Stages 08–10 finish!)*

---

## 1. Stage Status & Key Metrics

| Stage | Status | Key Verified Metrics & Findings |
| --- | --- | --- |
| **Stage 05 Audit** *(Task 3)* | **`PASS`** | Zero critical integrity/leakage issues. `Strict Doc R@5 = 0.9000` vs `Dedup Doc R@5 = 1.0000` explained 100% by `Q02` (*Maula Bux* outside raw top-5, rank 3 dedup across 20-pool). Identical 20-chunk pools verified (`SHA-256: 44386a...`). Pre-eval freeze verified (`14:26:32 UTC` < `14:26:58 UTC`). `65/65` active human-reviewed pairs (`≥60` MET). Reranker did **not** beat Hybrid (`passMRR 0.3667` vs `0.4033`; keep Hybrid RRF default). |
| **Stage 06** *(Task 4.1)* | **`COMPLETED`** | Dynamic extraction matches `review_example.json` without hardcoding. Petition receipt date = **`missing`**. `v1` (ACTIVE) vs `v2` (INACTIVE) diff isolates `R2`/`R5` (`2026-03-28 → 2026-03-30`). `C01–C09`: **`Accuracy = 1.0000 (9/9)`**, **`FAR = 0.0000 (0/6)`**, `TP=3, TN=6, FP=0, FN=0`. `C07` redacted after `AccessGuard` denial (`0` Client B leaks). |
| **Stage 07** *(Task 4.2)* | **`COMPLETED`** | Dataset audit: `80/10/10` meetings, `3,893 / 316 / 337 = 4,546` spans, `12` classes, `0` errors. Full-weight fine-tuning of `cross-encoder/ms-marco-MiniLM-L-6-v2` (`3` epochs, `bs=16`, `len=96`, class-weighted CE, `peak_ram=1,075 MiB`): **`dev macro-F1 = 0.7604`** (`init = 0.0160`, `TF-IDF = 0.5444`); single frozen **`public_eval macro-F1 = 0.7349`**, **`acc = 0.7181`** (`init = 0.0179`, `TF-IDF = 0.5110`). `8/12` classes `F1 ≥ 0.81`. Client A minutes generated strictly from predicted roles (`AccessGuard` verified). |

---

## 2. Privacy, Provenance & Protected Artifact Verification

- **Protected Stage 03, 04, 05 v1/v2 & v3 dataset hashes:** `protected_10_unchanged: True`, `v3_dataset_4_unchanged: True`, `working_copy_unchanged: True`.
- **Client Isolation:** `5/5` Stage 06 isolation checks passed; `C07` returned `unsupported` (`REDACTED`); Client B blocked from `matter-a-meeting` minutes (`client_b_minutes_access_blocked = true`); `0` confidential Client B strings (`Malabar Trading`, `Coastal Devices`, `B-LOTUS-963`, `210,000`) in any Stage 06/07 output.

---

## 3. Regression Test Results

- **Full Core Stage 01–07 Suite:** **`59 passed in 54.91s`** (`tests/test_data_integrity.py`, `test_smoke.py`, `test_ingestion.py`, `test_ocr.py`, `test_registry.py`, `test_security.py`, `test_chunking.py`, `test_graphrag.py`, `test_stage05_v3_dataset.py`, `test_stage06_legal_review.py`, `test_stage07_meetings.py`).
- **Historical pre-human-review test note (transparent):** `tests/test_stage05_v2_dataset.py` (`4/5`) and `tests/test_human_review_workflow.py` assert the pre-review blank `manual_review_working_copy.csv` SHA-256 (`f36974ac...`) prior to the human owner's completed 70/70 review (`d6f8a269...`); they were intentionally left unmodified as historical records.

---

## 4. Unresolved Issues & Limitations

1. **Stage 05 Reranker:** Did not beat Stage 03 Hybrid RRF baseline on `Q01–Q10` (`max_length=256`, `49`-pair train set, `10` `train`-only `sc-fe54c077efe58bec` easy negatives).
2. **Stage 06 Claim Checker:** Synthetic `n=9` scenario evaluation confirms rule fidelity, not open-domain legal NLI generalization.
3. **Stage 07 Meeting Classifier:** Weakest class is **`FACT` (`F1 = 0.1250`, `3/41` recall)** confused into **`DOCUMENT_STATUS` (`F1 = 0.4058`, `39` FPs)**, plus moderate **`DECISION` (`F1 = 0.4688`)**. Minor downstream propagation visible in Client A minutes (`M01` header, `M04`/`M09` decision↔action swap). `BAAI/bge-small-en-v1.5` (12 layers) timed out >15 min under tight free RAM (`2.47 GiB`), so 6-layer `ms-marco-MiniLM-L-6-v2` was used.

---

## 5. Requirements Status & Recommended Next Stage

- **Met (core backend/ML/eval):** Tasks **1, 2.1, 2.2, 3 (`≥60` human-reviewed pairs MET), 4.1, and 4.2** (`31 / 48` core requirements complete; UI integration views pending Stage 09).
- **Remaining:**
  - **Stage 08 — Task 5:** Dependability, version-switch toggle test (`v1 → v2` keeping old `v1` citation superseded), `failure` trace injection, and before/after full-corpus performance benchmark (`T5-01` – `T5-07`).
  - **Stage 09:** Full multi-tab Streamlit UI uniting all modules.
  - **Stage 10:** `README.md`, `≤2`-page technical report, clean Code ZIP, 3–4 min video demo, 10 handwritten answers PDF.

**Exact Next Recommended Stage:** **Stage 08 (Task 5 — Dependability, Optimization & Benchmarks).**  
**STOPPED here — Stages 08, 09, and 10 have NOT been started.**
