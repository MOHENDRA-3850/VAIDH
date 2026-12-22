# VAIDH — Stage 05 Final Read-Only Audit

**Audit Date:** 2026-12-20  
**Executive Verdict:** **`PASS — NO CRITICAL INTEGRITY, LEAKAGE, OR REPRODUCIBILITY ISSUES FOUND`** *(proceeding to Stage 06)*  
**Protected Files Modified:** **NONE** (read-only audit)  
**Retraining Performed:** **NONE**

---

## 1. Task 05-A — Document Recall@5 Discrepancy (`0.9000` vs `1.0000`)

**Exact Root Cause:** Two different evaluation cutoffs on **`Q02`** — *NOT* an alias mismatch, bug, or dataset change.

- **Exact evaluator definitions (`vaidh/reranker/reranker_evaluator.py` + `vaidh/utils/metrics.py`):**
  - **`strict_doc_recall_at_5`** (strict raw top-5 chunk window): Takes `candidates[:5]` **first**, deduplicates document IDs inside those 5 chunks, then checks hits against `gold_docs`:
    `strict_top5_docs = [c["document_id"] for c in candidates[:5]]`
  - **`dedup_doc_recall_at_5`** (Stage 03 convention — deduplicate full 20-pool, then top-5 unique docs): Passes **all 20** pool doc IDs into `recall_at_k(all_docs, gold_docs, k=5)` which deduplicates while iterating and stops after `5` *unique* documents.
- **Exact per-query cause (`Q02`, gold `sc-7e4e483983b04ca5` — *Maula Bux*):**
  - Raw Hybrid top-5 chunks: `['sc-2438a5933b0f5db1', 'sc-2438a5933b0f5db1', 'sc-26aa2adfaf277f30', 'sc-2438a5933b0f5db1', 'sc-2438a5933b0f5db1']` (`strictR = 0.0`, `strictMRR = 0.0000`).
  - Deduplicated top-5 unique docs from the 20-pool: `['sc-2438a5933b0f5db1', 'sc-26aa2adfaf277f30', 'sc-7e4e483983b04ca5', 'sc-796c056cd27c4167']` (`dedupR = 1.0`, `dedupMRR = 0.3333`).
  - **All other 9 queries (`Q01`, `Q03–Q10`) match identically** between strict and dedup (`(1.0−0.0)/10 = 0.1000` Recall diff; `0.3333/10 = 0.0334` MRR diff!).
- **Methodological fairness:** **Fair**, because Hybrid baseline, Pretrained Zero-Shot, and Frozen v3 reranker are all scored under **both** definitions simultaneously on the identical 20-chunk pool.

---

## 2. Task 05-B — Identical Candidate-Pool Verification

- **Pool file:** `artifacts/stage03/hybrid_candidate_pools_q01_q10.jsonl`
- **SHA-256:** `44386a4badd103c143a585a9e3d47b54c849dd7021752c6e842eb69e04ab3c77` *(unchanged)*
- **Verified programmatically:** `all_10_queries_exact_same_20_chunk_ids: True` (`20` chunk IDs per query across `Q01–Q10`, identical set scored by `hybrid_baseline`, `pretrained_zero_shot`, and `frozen_v3_config_a_pairwise_full49`). Same `retrieval_reference_passages.jsonl` and cutoff `k=5`, overlap threshold `0.30`.

---

## 3. Task 05-C — Checkpoint Freeze & Evaluation Leakage

- `ablation_results_v3.json`: `created_utc = 2026-12-20T14:26:32.570332+00:00`, `public_eval_accessed_during_training_or_selection = False`.
- `selection_and_freeze.json`: `frozen_utc = 2026-12-20T14:26:32.603069+00:00`, `public_eval_accessed_before_freeze = False`, `selected_model = config_a_pairwise_full49`.
- `public_eval_metrics_v3.json` written strictly **after** freeze (saved at epoch timestamp `1797776818.85` ≈ `14:26:58 UTC`, ~`26s` after freeze for 2×200-pair CPU inference!).
- `public_eval` was **not** used for training, checkpoint selection, or hyperparameter tuning.

---

## 4. Task 05-D — Execution Status (Initial Exit Code 1 Explained)

- **Confirmed:** All 3 training runs (`config_a_pairwise_full49`, `config_b_bce_full49`, `config_c_pairwise_no_shortcut39`) completed all epochs and saved full checkpoints (`config.json`, `model.safetensors`, `tokenizer.json`, `tokenizer_config.json`, `training_metadata.json`).
- `ablation_results_v3.json`, `selection_and_freeze.json`, and `public_eval_metrics_v3.json` all saved completely before the crash.
- **Exact error cause:** Final stdout `print()` line referenced `eval_results["aggregate"]` instead of `eval_results["aggregate_metrics"]` — purely a post-computation reporting/print typo (subsequently corrected in `scripts/run_stage05_v3.py`). No retraining needed.

---

## 5. Task 05-E — Dataset Verification (`v3_human_reviewed`)

- Total human-reviewed rows accounted for: **`70`** (`49` train + `16` val + `5` excluded = `70`).
- Active human-reviewed binary pairs: **`65`** (`≥60` requirement **MET**).
- Train/val origin family overlap: **`[]` (`0`)** · Passage family overlap: **`[]` (`0`)** · Exact passage SHA-256 overlap: **`[]` (`0`)**.
- Exclusions verified: `['RR-007', 'RR-055', 'RR-060', 'RR-065', 'RR-070']`.
- Documented human overrides verified (`6`): `['RR-002', 'RR-016', 'RR-017', 'RR-018', 'RR-022', 'RR-027']`.
- Human-review provenance: confirmed authentic project-owner review; `RR-001` correction explicitly logged in `reviewer_correction_log.json`.

---

## 6. Task 05-F — Ablation & Aggregate Reproducibility

Recomputed all aggregate metrics directly from `public_eval_metrics_v3.json`'s `per_question` scores (zero retraining):
- **`hybrid_baseline`:** `match=True` — `strictR=0.90`, `strictMRR=0.7833`, `dedupR=1.00`, `dedupMRR=0.8167`, `passR=0.60`, `passMRR=0.4033`.
- **`pretrained_zero_shot`:** `match=True` — `strictR=0.85`, `strictMRR=0.7333`, `dedupR=1.00`, `dedupMRR=0.7583`, `passR=0.50`, `passMRR=0.3833`.
- **`frozen_v3_config_a_pairwise_full49`:** `match=True` — `strictR=0.85`, `strictMRR=0.7333`, `dedupR=1.00`, `dedupMRR=0.7583`, `passR=0.50`, `passMRR=0.3667`.
- Validation ablation ranking (`ablation_results_v3.json`): Zero-shot `gap=6.1961` > Config A `pairwise_full49` `5.9890` > Config C `pairwise_no_shortcut39` `5.6407` > Config B `bce_full49` `5.3986` (all `val_mrr_at_5=1.0`, `pairwise_acc=0.8750`).

---

## 7. Remaining Limitations
1. Reranker did **not** beat Stage 03 Hybrid baseline on `Q01–Q10` (keep Hybrid RRF as default ranker).
2. `max_length=256` truncation, small `49`-pair train set, `sc-fe54c077efe58bec` remaining in `10` `train`-only easy negatives (`0` leakage to `val`), and `16`-row `val` split.
3. UI view pending Stage 09.

**Audit Verdict: PASS — Proceeding cleanly to Stage 06.**
