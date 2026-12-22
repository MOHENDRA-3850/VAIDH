# VAIDH — Stage 05 Final Technical Report
## Human-Reviewed Supervised Reranker Training, Controlled Ablations & Frozen Public Evaluation (`Q01–Q10`)

**Date:** 2026-12-20  
**Dataset Version:** `artifacts/stage05/dataset/v3_human_reviewed/` (`65` active human-reviewed binary pairs; `70 / 70` total reviewed before documented exclusions)  
**Assignment ≥60 Manually Checked Pairs Requirement:** **`MET (65 / 60 active; 70 / 70 reviewed)`**  
**Did the Reranker Improve Over the Frozen Hybrid Baseline on `Q01–Q10`?** **`NO`** *(honest regression reported below; `Q05` improved, `Q02/Q04/Q07/Q10` regressed).*  
**Stage 06 / Stage 07:** **NOT STARTED**  
**Protected Artifacts:** **ALL `14/14` verified SHA-256 unchanged** (Stage 03 pools, Stage 04 graph, Stage 05 v1 & v2, original `manual_review_sheet.csv`, `v3_human_reviewed/` dataset files).

---

## 1. Human-Reviewed Dataset Provenance (`v3_human_reviewed`)

- **Review source:** All `70` decisions in [manual_review_working_copy.csv](artifacts/stage05/dataset/manual_review_working_copy.csv) were independently studied, decided, and submitted by the human reviewer (project owner) through the local Streamlit review UI (`app/review_app.py`).
- **Authorized single-cell correction:** `RR-001` `reviewer_decision` corrected `NOT_RELEVANT` → `RELEVANT` matching verbatim `reviewer_notes` (`"Agree with proposed label..."`), logged in [reviewer_correction_log.json](artifacts/stage05/dataset/v3_human_reviewed/reviewer_correction_log.json).
- **Human overrides preserved (`6` total):** `RR-002` (`1→0`), `RR-016` (`1→0`), `RR-017` (`1→0`), `RR-018` (`0→1`), `RR-022` (`1→0`), `RR-027` (`1→0`).
- **Documented exclusions (`5` total, [excluded_pairs.json](artifacts/stage05/dataset/v3_human_reviewed/excluded_pairs.json)):**
  - `RR-007` (`TQ02`, `train`): near-duplicate (`1,497/1,497` chars inside `RR-006`).
  - `RR-055, RR-060, RR-065, RR-070` (`VQ01–VQ04`, `val`): `family-190a6e673f57dd04` (`sc-fe54c077efe58bec`) excluded from `val` to guarantee **strict `0` train/val case-family & exact-passage overlap**.
- **Active split summary ([dataset_manifest.json](artifacts/stage05/dataset/v3_human_reviewed/dataset_manifest.json)):**
  - **`train_pairs_v3.jsonl`:** **`49`** human-reviewed rows (`15` pos, `34` neg; `10/10` train Qs with both pos & neg; `10` origin families; `24` passage families; **`49` pairwise triplets**).
  - **`val_pairs_v3.jsonl`:** **`16`** human-reviewed rows (`8` pos, `8` neg — `2` pos + `2` hard_neg per Q, `0` easy negatives; `4/4` val Qs; `4` disjoint origin families; `12` passage families; **`16` pairwise triplets**).
  - **Leakage & privacy:** `0` origin/passage/exact-SHA-256 train↔val overlaps; `0` anti-leakage guard violations (`449` 80-char public ref windows checked); `0` private Client A/B markers.

---

## 2. Final Training & Controlled Ablations (`val_pairs_v3.jsonl`, `seed=42`)

**Common Architecture & Hyperparameters (`cross-encoder/ms-marco-MiniLM-L-6-v2`, full-weight fine-tuning):**  
`epochs=3`, `batch_size=4`, `lr=2e-5`, `weight_decay=0.01`, `max_length=256`, `patience=2`, `seed=42`, `margin=1.0` (pairwise only). **`public_eval` (`Q01–Q10`) was NEVER accessed during training, early stopping, or model selection.**

### Audit of Prior v2 Exploratory Run
In `v2_ai_assisted`, both fine-tuned runs (`45` triplets / `44` rows) saturated at `val_mrr_at_5 = 1.0000` while narrowing the `positive − hard_negative` logit gap relative to zero-shot (`6.1961 → 5.5460 / 5.3859`). This motivated explicitly tracking **validation logit separation gap** and **pairwise accuracy** alongside `val_mrr_at_5`, plus running a **train-side shortcut ablation** (`49` full vs `39` without `sc-fe54c077efe58bec`)!

### Exact v3 Training Curves & Validation Diagnostics ([ablation_results_v3.json](artifacts/stage05/v3_human_reviewed/ablation_results_v3.json))

| Model / Ablation | Train Rows (`Examples`) | Ep1 Loss | Ep2 Loss | Ep3 Loss | Best Ep | Val MRR@5 | Val Pairwise Acc | `mean(pos)` | `mean(hard_neg)` | **`pos − neg` Gap** | Peak RAM | Elapsed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Pretrained Zero-Shot** | `0` | — | — | — | — | `1.0000` | `0.8750` | `+1.4806` | `-4.7154` | **`6.1961`** | — | — |
| **Run A (`pairwise_full49`)** *(selected)* | `49` (`49` triplets) | `0.332502` | `0.257217` | `0.073501` | `1` | `1.0000` | `0.8750` | `+1.2035` | `-4.7855` | **`5.9890`** *(−0.2071)* | `1041.73 MiB` | `124.81s` |
| **Run B (`bce_full49`)** *(objective ablation)* | `49` (`49` rows) | `0.840602` | `0.539074` | `0.308854` | `1` | `1.0000` | `0.8750` | `+1.9339` | `-3.4648` | **`5.3986`** *(−0.7975)* | `1013.49 MiB` | `69.27s` |
| **Run C (`pairwise_no_shortcut39`)** *(shortcut ablation)* | `39` (`34` triplets) | `0.832434` | `0.221285` | `0.129425` | `1` | `1.0000` | `0.8750` | `+1.0788` | `-4.5619` | **`5.6407`** *(−0.5554)* | `910.88 MiB` | `89.42s` |

### Selection & Freeze ([selection_and_freeze.json](artifacts/stage05/v3_human_reviewed/selection_and_freeze.json))
- **Deterministic rule (frozen BEFORE `public_eval`):** primary `val_mrr_at_5 DESC`, tie-breaker 1 `val pairwise_accuracy DESC`, tie-breaker 2 `val pos_minus_neg_gap DESC`.
- **Selected fine-tuned checkpoint:** **`config_a_pairwise_full49`** (`5.9890 > 5.6407 > 5.3986`), outperforming both Run B (`pointwise_bce`, `−0.5904` smaller gap) and Run C (`no_shortcut39`, `−0.3483` smaller gap — likely due to fewer training triplets: `34` vs `49`).
- **Honest observation vs Zero-Shot:** **Pretrained zero-shot achieved the largest validation logit separation gap (`6.1961`) — larger than all three fine-tuned runs (`5.9890`, `5.6407`, `5.3986`)!** Fine-tuning improved *neither* `val_mrr_at_5` (`1.0` ceiling) *nor* `pairwise_accuracy` (`0.8750` — notice `min_pos_logit = -10.94` to `-11.09` from the difficult `VQ01` pleading pair!).

---

## 3. Frozen Public Evaluation on Identical Stage 03 Hybrid Top-20 Pools (`Q01–Q10`)

*Pool file: `artifacts/stage03/hybrid_candidate_pools_q01_q10.jsonl` (`20` candidates per query, untouched; zero gold passages injected; overlap threshold `0.30`). Reference: [public_eval_metrics_v3.json](artifacts/stage05/v3_human_reviewed/public_eval_metrics_v3.json).*

### Aggregate Results (`Q01–Q10` Mean)

| Model | Strict Doc R@5 | Strict Doc MRR@5 | Dedup Doc R@5 | Dedup Doc MRR@5 | Passage R@5 | Passage MRR@5 | Inference Time (200 pairs) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Hybrid Baseline (Stage 03)** | **`0.9000`** | **`0.7833`** | **`1.0000`** | **`0.8167`** | **`0.6000`** | **`0.4033`** | `0.00s` |
| **Pretrained Zero-Shot** | `0.8500` | `0.7333` | `1.0000` | `0.7583` | `0.5000` | `0.3833` | `13.02s` |
| **Frozen v3 (`config_a_pairwise_full49`)** | `0.8500` *(−0.0500)* | `0.7333` *(−0.0500)* | `1.0000` *(0.0000)* | `0.7583` *(−0.0584)* | `0.5000` *(−0.1000)* | `0.3667` *(−0.0366)* | `13.18s` |

### Per-Query Comparison (`StrictDocR@5 / StrictDocMRR@5 / DedupDocMRR@5 / PassR@5 / PassMRR@5`)

| Query | Hybrid Baseline (Stage 03) | Pretrained Zero-Shot | Frozen v3 (`config_a_pairwise_full49`) | Delta vs Hybrid |
| --- | --- | --- | --- | --- |
| `Q01` | `1.0 / 0.333 / 0.333 / 0.0 / 0.000` | `1.0 / 0.333 / 0.333 / 0.0 / 0.000` | `1.0 / 0.333 / 0.333 / 0.0 / 0.000` | Tied |
| `Q02` | `0.0 / 0.000 / 0.333 / 0.0 / 0.000` | `0.0 / 0.000 / 0.250 / 0.0 / 0.000` | `0.0 / 0.000 / 0.250 / 0.0 / 0.000` | Regressed (`dedupDocMRR −0.083`) |
| `Q03` | `1.0 / 1.000 / 1.000 / 1.0 / 1.000` | `1.0 / 1.000 / 1.000 / 1.0 / 1.000` | `1.0 / 1.000 / 1.000 / 1.0 / 1.000` | Tied |
| `Q04` | `1.0 / 1.000 / 1.000 / 1.0 / 0.200` | `1.0 / 0.500 / 0.500 / 0.0 / 0.000` | `1.0 / 0.500 / 0.500 / 0.0 / 0.000` | Regressed (`passR −1.0`, `strictDocMRR −0.5`) |
| **`Q05`** | `1.0 / 0.500 / 0.500 / 1.0 / 0.500` | `1.0 / 1.000 / 1.000 / 1.0 / 1.000` | **`1.0 / 1.000 / 1.000 / 1.0 / 1.000`** | **Improved (`strictDocMRR +0.5`, `passMRR +0.5`)** |
| `Q06` | `1.0 / 1.000 / 1.000 / 0.0 / 0.000` | `1.0 / 1.000 / 1.000 / 0.0 / 0.000` | `1.0 / 1.000 / 1.000 / 0.0 / 0.000` | Tied |
| `Q07` | `1.0 / 1.000 / 1.000 / 1.0 / 1.000` | `1.0 / 1.000 / 1.000 / 1.0 / 0.333` | `1.0 / 1.000 / 1.000 / 1.0 / 0.333` | Regressed (`passMRR −0.667`) |
| `Q08` | `1.0 / 1.000 / 1.000 / 1.0 / 0.333` | `1.0 / 1.000 / 1.000 / 1.0 / 0.500` | `1.0 / 1.000 / 1.000 / 1.0 / 0.333` | Tied *(−0.167 vs zero-shot)* |
| `Q09` | `1.0 / 1.000 / 1.000 / 1.0 / 1.000` | `1.0 / 1.000 / 1.000 / 1.0 / 1.000` | `1.0 / 1.000 / 1.000 / 1.0 / 1.000` | Tied |
| `Q10` | `1.0 / 1.000 / 1.000 / 0.0 / 0.000` | `0.5 / 0.500 / 0.500 / 0.0 / 0.000` | `0.5 / 0.500 / 0.500 / 0.0 / 0.000` | Regressed (`strictDocR −0.5`, `strictDocMRR −0.5`) |

---

## 4. Honest Error Analysis & Limitations

1. **No net gain over Stage 03 Hybrid baseline:** Replacing RRF scores outright with `cross-encoder/ms-marco-MiniLM-L-6-v2` (both zero-shot and fine-tuned on `49` human-reviewed pairs) regressed aggregate `Strict Doc R@5` (`0.90 → 0.85`), `Strict Doc MRR@5` (`0.7833 → 0.7333`), `Dedup Doc MRR@5` (`0.8167 → 0.7583`), `Passage R@5` (`0.60 → 0.50`), and `Passage MRR@5` (`0.4033 → 0.3667`).
2. **Root causes:**
   - **`max_length=256` truncation** clips the tails of longer Indian Supreme Court chunks (where holdings often appear).
   - **Small training sample (`49` pairs / `49` triplets)** updating all ~22.7M parameters induces slight overfitting (`pos − neg` validation gap shrunk from `6.1961` to `5.9890`, and `Q08` `passMRR` fell `0.500 → 0.333` vs zero-shot).
   - **Hard score replacement vs RRF blending:** Dropping Stage 03's BM25/Dense RRF ranks hurts queries where exact statutory phrasing or rare legal terms matter (`Q04`, `Q07`, `Q10`).
   - **Dataset limitations retained transparently:** `sc-fe54c077efe58bec` remained in `10` `train`-only easy negatives (`0` train/val leakage; tested in Run C ablation); `15/34` train class imbalance; small `16`-row `val` split (`4` Qs; `VQ01` positives `RR-051/052` are LIC pleadings); `RR-041/042` are appealed High Court recitals; `RR-002` and `RR-034` reuse the same chunk inside `train` (both consistently labelled `0`).
   - **Stage 00 reference leakage note:** `sc-a2ed0c333c005b26` (*Kailash Nath*) and `sc-74f1b1c23655d62b` (*Saw Pipes* collision) remained strictly excluded from all training/validation splits (`0` violations).
3. **Practical deployment recommendation:** **Keep Stage 03 Hybrid RRF (`k=60`) as the default primary ranker**, while preserving the frozen `v3` reranker checkpoint as the compliant Task 3 supervised artifact (and documenting clearly why it should not replace Hybrid outright without score blending + longer context + larger training data).

---

## 5. Verification, Tests & Artifacts

- `scripts/validate_human_review.py --check-min-60`: **`VALIDATION PASSED` (`exit 0`, `70/70 TRUE`, `6` overrides)**
- `pytest tests/test_stage05_v3_dataset.py -v`: **`5 passed`**
- Protected SHA-256 checks: `10/10` Stage 03/04/v1/v2 artifacts unchanged, `4/4` `v3_human_reviewed` dataset files unchanged, working copy hash unchanged (`d6f8a269c91b2e63fcac386888a9485778ad9c2893ba743a521d037b1738a40b`).
- **Artifacts saved under `artifacts/stage05/v3_human_reviewed/`:**
  - [ablation_results_v3.json](artifacts/stage05/v3_human_reviewed/ablation_results_v3.json)
  - [selection_and_freeze.json](artifacts/stage05/v3_human_reviewed/selection_and_freeze.json)
  - [public_eval_metrics_v3.json](artifacts/stage05/v3_human_reviewed/public_eval_metrics_v3.json)
  - `models/config_a_pairwise_full49/` *(selected frozen checkpoint)*
  - `models/config_b_bce_full49/` *(objective ablation checkpoint)*
  - `models/config_c_pairwise_no_shortcut39/` *(shortcut ablation checkpoint)*
- **Script & logs:** [scripts/run_stage05_v3.py](scripts/run_stage05_v3.py), `logs/stage05_v3_final.log`
- **Note on `scripts/run_stage05_v3.py` exit:** Training, selection, freeze, and `public_eval_metrics_v3.json` all completed and saved cleanly; a final stdout print typo (`"aggregate"` instead of `"aggregate_metrics"`) was subsequently fixed without rerunning training.

**Stage 05 is now COMPLETE (pending Stage 09 UI view). Stopped here — Stage 06 and Stage 07 have NOT been started.**
