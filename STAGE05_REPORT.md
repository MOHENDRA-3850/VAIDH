# VAIDH — Stage 05 Report (Post Read-Only Audit)
## Supervised Passage Reranker Training, Controlled Ablation & Q01–Q10 Evaluation

**Generated:** 2026-12-20  
**Audited (Read-Only):** 2026-12-20 — **No checkpoints, Stage 03 pools, datasets, or eval scores were modified.**  
**Environment:** `.venv` (`Python 3.12.1`, `torch 2.16.0+cpu`, `transformers 5.27.1`, CPU-only, `batch_size=4`, `max_length=256`)

---

## 1. Clear Status Separation

| Category | Status | Details |
| --- | --- | --- |
| **Engineering completed** | **`COMPLETED`** | `leakage_guard.py`, `dataset_builder.py`, `cross_encoder_reranker.py`, `reranker_evaluator.py`, `scripts/run_stage05.py`, `tests/test_reranker.py`, `MANUAL_REVIEW_GUIDE.md`, and `61/61` passing tests (`logs/stage05_pytest.log`). |
| **Experiments completed** | **`COMPLETED`** | Controlled single-factor ablation (`Config A` pairwise margin vs `Config B` pointwise BCE), frozen full-weight fine-tuned checkpoints, zero-shot reference, and Q01–Q10 evaluation over identical Stage 03 top-20 Hybrid pools. |
| **Human verification pending** | **`PENDING (0/70)`** | All 70 pairs in `artifacts/stage05/dataset/manual_review_sheet.csv` are stamped `ai_source_reviewed_pending_human_confirmation` / `PENDING`. **The assignment requirement of ≥60 manually checked pairs is NOT yet satisfied.** |
| **Remaining assignment requirements** | **`OPEN`** | (1) Human review & confirmation of ≥60 pairs via `MANUAL_REVIEW_GUIDE.md`; (2) fixing the single shared `easy_negative` passage (`sc-fe54c077efe58bec`) before any clean final retrain; (3) Stage 06 (Task 4.1 evidence comparison & claims), Stage 07 (Task 4.2 meeting classifier & Client A minutes), Stage 08 (Task 5 dependability/benchmarks), Stage 09 (Streamlit UI), Stage 10 (README, ≤2-page report, video, 10 handwritten answers). |

---

## 2. Exact Training-Count Audit (Resolving All Count Questions)

**Why triplet counts differ from pair counts:**  
In `vaidh/reranker/cross_encoder_reranker.py` (`_build_pairwise_triplets()`), **Config A (`pairwise_margin` using `MarginRankingLoss`)** forms the Cartesian product `(positive, negative)` **per question**:
- Each question in `train_pairs.jsonl`, `val_pairs.jsonl`, and `all_pairs.jsonl` has **`2` positives (`label=1`) and `3` negatives (`label=0`)** (`2` hard + `1` easy) → **`2 × 3 = 6` pairwise triplets per question**.
- **Config B (`pointwise_bce` using `BCEWithLogitsLoss`)** consumes individual `(question, passage, label)` **rows** (`5` rows per question).

| Dataset File | Questions | Pair Rows | `pos` / `neg` per Q | Pairwise Triplets (`pos × neg`) |
| --- | ---: | ---: | --- | ---: |
| `train_pairs.jsonl` (`TQ01–TQ10`) | `10` | **`50`** | `2` / `3` | **`60`** (`10 × 6`) |
| `val_pairs.jsonl` (`VQ01–VQ04`) | `4` | **`20`** | `2` / `3` | **`24`** (`4 × 6`, **never trained on during ablation**) |
| `all_pairs.jsonl` (`TQ01–TQ10` + `VQ01–VQ04`) | `14` | **`70`** | `2` / `3` | **`84`** (`14 × 6`) |

| Run (`artifacts/stage05/ablation_results.json`) | Trained On (Exact Source) | `train_examples` (Exact Unit) | Validated On | Val MRR@5 Before | Best Val MRR@5 (Ep) | Peak RAM | Elapsed |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| **`config_a_pairwise_val`** *(ablation)* | `train_pairs.jsonl` (`TQ01–TQ10`) | **`60` triplets** | `val_pairs.jsonl` (`20` rows / `VQ01–VQ04`) | `1.0000` | `1.0000` (`ep 1`) | `1087.36 MiB` | `188.68s` |
| **`config_b_bce_val`** *(ablation)* | `train_pairs.jsonl` (`TQ01–TQ10`) | **`50` pair rows** | `val_pairs.jsonl` (`20` rows / `VQ01–VQ04`) | `1.0000` | `1.0000` (`ep 1`) | `958.04 MiB` | `78.98s` |
| **`config_a_frozen`** *(final frozen)* | `all_pairs.jsonl` (`TQ01–TQ10` + `VQ01–VQ04`) | **`84` triplets** | None (frozen at `ep 1`) | — | — | `889.79 MiB` | — |
| **`config_b_frozen`** *(final frozen)* | `all_pairs.jsonl` (`TQ01–TQ10` + `VQ01–VQ04`) | **`70` pair rows** | None (frozen at `ep 1`) | — | — | `962.51 MiB` | — |

*(Terminology correction: the earlier draft labeled the ablation table column `"Examples"` without specifying **triplets vs pair rows** and wrote `"Config A (pairwise_margin val)"`, which looked ambiguous. Confirmed strictly from `ablation_results.json` and `train_stage05` code: **all 20 validation rows (`VQ01–VQ04`) were excluded from training during the ablation runs** and used exclusively for validation scoring.)*

---

## 3. Family-Disjointness & Validation Reliability Audit

### A. Disjointness Check (Two Levels Audited)
- **`origin_case_family_id` overlap (`train` vs `val`):** **`[]` (`0` overlap — 100% disjoint)** (`10` train families vs `4` val families).
- **`question_id` overlap (`train` vs `val`):** **`[]` (`0` overlap — 100% disjoint)**.
- **ALL `positive` & `hard_negative` passage `case_family_id` overlap (`train` vs `val`):** **`[]` (`0` overlap)**.
- **⚠️ AUDIT FINDING — Shared `easy_negative` Passage (`family-190a6e673f57dd04`):**  
  One single `easy_negative` document — **`sc-fe54c077efe58bec`** (`family-190a6e673f57dd04`) — was selected repeatedly by `for ch in reversed(safe_train_chunks): ... break` in `dataset_builder.py` for **all 14 questions** (`RR-005, RR-010, ..., RR-050` in `train_pairs.jsonl` and `RR-055, RR-060, RR-065, RR-070` in `val_pairs.jsonl`).
  - **Impact:** That unrelated easy-negative passage appeared in both splits (minor — it is an obvious off-topic negative from a single case, NOT an origin case or hard negative — **but strictly speaking it violates complete passage-level family disjointness**). Recorded honestly without modifying the audited files; fix before any final post-human-review retrain.

### B. Validation MRR@5 Calculation & Ceiling Tie
- **Exact Calculation (`evaluate_val_mrr()`):** Scores every validation `(question, passage)` pair with the cross-encoder logit, sorts descending per question (`VQ01`, `VQ02`, `VQ03`, `VQ04`), finds rank of the **first** relevant (`label=1`) passage (`1/rank`, cutoff `k=5`), and averages across the 4 questions.
- **Best-Epoch Selection:** Strictly used `val_mrr_at_5` (`patience=2`); `public_eval` (`Q01–Q10`) was **never** accessed during training, early stopping, or selection.
- **Why Both Achieved `val_mrr_at_5 = 1.0000` (Every Epoch, Including Before Training):**
  - Pretrained `cross-encoder/ms-marco-MiniLM-L-6-v2` **already** scored `1.0000` on all four validation questions (`VQ01–VQ04`) *before* a single gradient update (`val_mrr_before_training = 1.0`).
  - Each validation question came from a distinct legal topic (insurance tribunal, registration/pre-emption, IPC 326A/326B, specific performance deposit) compared against *cross-document* BM25 negatives from other cases — making top-1 separation trivial for MS-MARCO.
- **Reliability Limitation:** With only **`4` validation questions**, zero-shot ceiling saturation (`1.0000` vs `1.0000`), and one shared `easy_negative` passage (`sc-fe54c077efe58bec`), **this validation split cannot distinguish generalization quality between Config A and Config B and does NOT establish strong generalization.** Within-document hard negatives and more human-checked validation questions are recommended before any future iteration.

---

## 4. Training Mode Disclosure & Exact Training Curves

- **Model:** `cross-encoder/ms-marco-MiniLM-L-6-v2` (~90 MB, ~22.7M params), **`full_weight_fine_tuning`** via `AdamW` (`lr=2e-5`, `weight_decay=0.01`, `batch_size=4`, `max_length=256`, `seed=42`).
- **Config A (`pairwise_margin` val, `60` triplets/ep, `15` steps/ep):** `ep1 loss=0.629855 (val=1.0)` → `ep2 loss=0.231103 (val=1.0)` → `ep3 loss=0.013700 (val=1.0)` (`early stop`, `best_epoch=1`).
- **Config B (`pointwise_bce` val, `50` rows/ep, `13` steps/ep):** `ep1 loss=1.000409 (val=1.0)` → `ep2 loss=0.703759 (val=1.0)` → `ep3 loss=0.401772 (val=1.0)` (`early stop`, `best_epoch=1`).
- **Config A frozen (`84` triplets, `21` steps):** `ep1 loss=0.487753`.
- **Config B frozen (`70` rows, `18` steps):** `ep1 loss=1.029679`.
- **Selection Tie-Break:** `config_a_pairwise_margin` selected by deterministic `>=` tie-break at `1.0000`; both frozen before Q01–Q10 evaluation.
- **Method Reference:** Nogueira & Cho (2019), *Passage Re-ranking with BERT*; Burges et al. (2005), *RankNet*.

---

## 5. Frozen Q01–Q10 Evaluation Results (Unchanged, Honest Regression)

*Identical Stage 03 frozen top-20 Hybrid pools (`hybrid_candidate_pools_q01_q10.jsonl`); zero gold passages inserted. Recall@20 pool ceiling: Doc `1.00`, Passage `0.80` (`Q06`/`Q10` gold passages absent from 20-pool).*

| Model | Strict Doc R@5 | Strict Doc MRR@5 | Dedup Doc R@5 | Dedup Doc MRR@5 | Passage R@5 | Passage MRR@5 | Inference (200 pairs) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Hybrid Baseline (Stage 03)** | **`0.9000`** | **`0.7833`** | **`1.0000`** | **`0.8167`** | **`0.6000`** | **`0.4033`** | `0.00s` |
| Pretrained Zero-Shot | `0.8500` | `0.7333` | `1.0000` | `0.7583` | `0.5000` | `0.3833` | `11.33s` |
| **Frozen Config A (`pairwise_margin`)** | `0.8500` | `0.7333` | `1.0000` | `0.7583` | `0.5000` | `0.3833` | `11.62s` |
| **Frozen Config B (`pointwise_bce`)** | `0.8500` | `0.7333` | `1.0000` | `0.7583` | `0.5000` | `0.3667` | `11.19s` |

- **Improved:** `Q05` (`pMRR 0.50→1.00`, `strictDocMRR 0.50→1.00`), `Q08` (Config A `pMRR 0.33→0.50` vs Config B `0.33`).
- **Regressed:** `Q04` (`pR 1.0→0.0`, `strictDocMRR 1.00→0.50`), `Q07` (`pMRR 1.00→0.33`), `Q10` (`strictDocMRR 1.00→0.50`).
- **Root causes:** `max_length=256` truncates tails of `232`-word legal chunks, MS-MARCO domain shift, cross-document vs within-document negatives, and replacing RRF scores instead of blending them.

---

## 6. Human Review CSV Audit (`artifacts/stage05/dataset/manual_review_sheet.csv`)

- **Rows:** **`70`** · **`human_confirmed`:** **`PENDING` on `70/70` rows** (unchanged!)
- **Required fields verified non-empty on all 70 rows:**
  - `row_id` (Pair ID) · `question_id` · `split_role` · `question` · `document_id` · `case_family_id` · `proposed_label` · `pair_kind` (`positive: 28`, `hard_negative: 28`, `easy_negative: 14`) · `offset_start` · `offset_end` · `passage_preview` (first 450 chars — full text in `all_pairs.jsonl`) · `reason` · `verification_method` · `human_confirmed`
- **Blank editable reviewer columns:** `human_label_override` (`70/70` blank), `human_notes` (`70/70` blank).
- **Instructions:** See `MANUAL_REVIEW_GUIDE.md`.

---

## 7. Anti-Leakage & Test Evidence (Read-Only Verified)
- `sc-a2ed0c333c005b26` (*Kailash Nath*) & `sc-74f1b1c23655d62b` (*Gujarat vs Saw Pipes*): excluded (`0` violations in `all_pairs.jsonl`).
- All Q01–Q10 reference docs & normalized 80-char substrings: excluded (`0` violations).
- Last full test suite (`logs/stage05_pytest.log`): **`61 passed in 42.56s`** (`FULL_EXIT=0`). *No code changes made during this read-only audit; tests were not re-run.*

**Stopped after Stage 05 final read-only audit — awaiting human review and approval before any retrain or Stage 06/07.**
