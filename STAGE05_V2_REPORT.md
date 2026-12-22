# VAIDH — Stage 05 v2 (`v2_ai_assisted`) Technical Report

**Generated:** 2026-12-20  
**Scope:** Non-destructive AI-assisted v2 dataset construction, strict quality checks, and exploratory cross-encoder training strictly on `train_pairs_v2.jsonl` → `val_pairs_v2.jsonl`.  
**Stage 05 Manual-Review Requirement (≥60 human-checked pairs):** **`NOT MET (0 / 60)`**  
**Stage 06 / Stage 07:** **NOT STARTED**  
**`public_eval` (`Q01–Q10`) Accessed:** **`FALSE` (strictly untouched)**

> **CRITICAL DISCLOSURE:** Every label in `artifacts/stage05/dataset/v2_ai_assisted/` is **AI-assisted** and **NOT human-confirmed** (`human_confirmed = false`, `reviewer_confirmed = PENDING` on all active and held rows). Nothing here substitutes for genuine human verification.

---

## 1. Phase 1 — Individual Audit of All 37 Proposed Corrections

All `37` proposals in [proposed_dataset_corrections.json](artifacts/stage05/dataset/proposed_dataset_corrections.json) were audited individually before building v2:

| Action Group | Count | Rows | v2 Decision | Rationale |
| --- | ---: | --- | --- | --- |
| Easy-negative replacements | `14` | `RR-005, 010, 015, 020, 025, 030, 035, 040, 045, 050, 055, 060, 065, 070` | **`APPLIED_IN_V2`** | Full candidate excerpts verified unrelated to target questions, `split == "train"`, `14` distinct docs & families, `0` leakage violations; eliminates `sc-fe54c077efe58bec` shortcut & train/val passage overlap. |
| Near-duplicate exclusion | `1` | `RR-007` | **`EXCLUDED_FROM_V2`** | `100%` of `RR-007` (`1,497/1,497` chars; `4260-5757`) is inside `RR-006` (`4206-5757`, 54-char shift). |
| Ambiguous / questionable labels | `5` | `RR-016, 017, 018, 022, 027` | **`HELD_UNRESOLVED`** (`label: null`) | Placed in `unresolved_pairs.json` instead of forcing binary labels (`RR-016, 017, 022, 027` lack legal rule; `RR-018` is a possible false negative). |
| Cross-question reuse | `1` | `RR-034` *(reuses `RR-002`)* | **`RETAINED_WITH_FLAG`** | Label `0` is legally valid for `TQ07`; reuse is within `train` only (`0` train/val leakage). Flagged on both `RR-002` and `RR-034`. |
| Evidence-type rationale updates | `13` | `RR-001, 002, 006, 021, 026, 031, 032, 041, 042, 046, 047, 051, 052` | **`RETAINED_WITH_UPDATED_METADATA`** | Rewrote over-claiming template `reason` fields to state actual evidence type (facts, party pleading, HC order, declined disposition). Stamped `polarity_risk_flag = HIGH_APPEALED_HC_ORDER` on **`RR-041`** and **`RR-042`**. |
| Optional stronger hard negatives | `3` | `RR-008, 059, 064` | **`DEFERRED_RETAIN_AS_IS`** | Clearly valid `label = 0`; no synthetic replacement introduced pending human review. |

*(Additional subtle hard-negative flags preserved: `RR-014` and `RR-044` tagged `RETAINED_WITH_SUBTLE_HNEG_FLAG`.)*

---

## 2. Phase 2 — New Versioned Dataset (`artifacts/stage05/dataset/v2_ai_assisted/`)

Created cleanly without modifying any v1 file:

- [train_pairs_v2.jsonl](artifacts/stage05/dataset/v2_ai_assisted/train_pairs_v2.jsonl) — **`44`** rows (`15` pos, `19` hard_neg, `10` easy_neg)
- [val_pairs_v2.jsonl](artifacts/stage05/dataset/v2_ai_assisted/val_pairs_v2.jsonl) — **`20`** rows (`8` pos, `8` hard_neg, `4` easy_neg)
- [unresolved_pairs.json](artifacts/stage05/dataset/v2_ai_assisted/unresolved_pairs.json) — **`5`** held rows (`label: null`)
- [correction_log.json](artifacts/stage05/dataset/v2_ai_assisted/correction_log.json) — **`70`** entries accounting for every v1 row
- [dataset_manifest.json](artifacts/stage05/dataset/v2_ai_assisted/dataset_manifest.json) — exact stats, checks, SHA-256 digests, and training gate
- [AI_LABEL_PROVENANCE.md](artifacts/stage05/dataset/v2_ai_assisted/AI_LABEL_PROVENANCE.md) — explicit non-human provenance record

### Exact Split & Count Summary

| Metric | `train_pairs_v2.jsonl` | `val_pairs_v2.jsonl` | Total Active v2 |
| --- | ---: | ---: | ---: |
| Total pair rows | **`44`** | **`20`** | **`64`** |
| Positives (`label = 1`) | `15` | `8` | `23` |
| Hard negatives (`label = 0`) | `19` | `8` | `27` |
| Easy negatives (`label = 0`, all replaced) | `10` | `4` | `14` |
| Questions present | `10` (`9` with pos & neg)* | `4` (all `4` with pos & neg) | `14` (`13` trainable for pairwise) |
| Distinct `origin_case_family_id` | `10` | `4` | `14` |
| Distinct passage `case_family_id` | `31` | `16` | `47` (**`0` overlap**) |
| Pairwise `(pos, neg)` triplets | **`45`** | `24` | `69` |

*\*`TQ04` has `0` positives and `2` negatives (`RR-019`, replaced `RR-020`) after holding `RR-016`, `RR-017`, and `RR-018`. Consequently, `TQ04` contributes **`0` triplets** to Config A (`pairwise_margin`) and **`2` negative-only rows** to Config B (`pointwise_bce`).*

---

## 3. Phase 3 — Dataset Quality Checks (All Passed)

| Check | Result |
| --- | --- |
| Duplicate `row_id`s across active + held | **`0`** (`69` unique IDs; `RR-007` excluded) |
| `origin_case_family_id` overlap (`train` vs `val`) | **`[]` (`0`)** |
| Passage `case_family_id` overlap (`train` vs `val`) | **`[]` (`0` — fixed from v1!)** |
| Exact passage SHA-256 overlap (`train` vs `val`) | **`0`** |
| Reused `sc-fe54c077efe58bec` present in active v2 | **`False` (`0` rows)** |
| Source offset mismatches / SHA-256 mismatches | **`0` / `0`** |
| Private Client A / Client B markers | **`0`** |
| Anti-leakage guard (`public_eval` / blacklist / 80-char ref) | **`0` violations** (`64/64` pass) |
| Labels valid binary (`0`/`1`) in active splits; `null` in held | **`True`** |
| All `human_confirmed == false` & `reviewer_confirmed == PENDING` | **`True`** |
| All `8` protected v1/Stage 03 SHA-256 hashes unchanged | **`True`** |

---

## 4. Phase 4 — Exploratory Retraining Decision & Results

**Decision:** **Technically justified as an EXPLORATORY AI-assisted train→val ablation ONLY** (passed all integrity checks, `9` positive-bearing train questions / `45` triplets / `10` train families / `4` disjoint val questions & families). Saved strictly under `artifacts/stage05/v2_ai_assisted/`. **`public_eval` (`Q01–Q10`) was NOT accessed**, so direct comparison against the frozen Stage 03 Hybrid baseline on `Q01–Q10` is **intentionally withheld** (comparing v2 `val_pairs_v2` against `Q01–Q10` Hybrid baseline would be methodologically invalid!).

### Exact Training Curves & Validation Diagnostics (`val_pairs_v2.jsonl`, `seed=42`, `batch_size=4`, `lr=2e-5`, `max_length=256`)

| Model | Train Examples | Ep1 Loss | Ep2 Loss | Ep3 Loss | Best Ep | Val MRR@5 | `mean(pos)` | `mean(hard_neg)` | `mean(easy_neg)` | **`pos − hard_neg` Gap** | Peak RAM | Elapsed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Pretrained Zero-Shot** | `0` | — | — | — | — | `1.0000` | `+1.4806` | `-4.7154` | `-10.9587` | **`6.1961`** | — | — |
| **v2 Config A (`pairwise_margin`)** | `45` triplets | `0.568297` | `0.200019` | `0.025989` | `1` | `1.0000` | `+1.5645` | `-3.9815` | `-10.0542` | **`5.5460`** *(−0.6501)* | `1093.14 MiB` | `106.92s` |
| **v2 Config B (`pointwise_bce`)** | `44` rows | `0.758322` | `0.444985` | `0.227921` | `1` | `1.0000` | `+2.6447` | `-2.7412` | `-10.1789` | **`5.3859`** *(−0.8102)* | `979.40 MiB` | `61.86s` |

### Key Technical Finding (Honest Negative Signal)
Although `val_mrr_at_5` remained saturated at **`1.0000`** across every epoch (matching v1), **both fine-tuned checkpoints *narrowed* the `mean(positive) − mean(hard_negative)` logit gap relative to pretrained zero-shot (`6.1961 → 5.5460` for Config A; `5.3859` for Config B)**. This provides direct validation-side evidence that full-weight fine-tuning of ~22.7M parameters on `44–45` cross-document pairs (with `max_length=256` truncation) reduces hard-negative separation margin rather than improving ranking generalization — consistent with the v1 `public_eval` regression.

### Limitations
1. **Not human-verified** (`0/60` confirmed).
2. **Tiny sample size** (`44` train rows / `45` triplets; `TQ04` has `0` positives; `4` val questions).
3. **Validation ceiling saturation** (`VQ01` positives `RR-051`/`RR-052` are LIC pleadings; cross-document negatives are easy for MS-MARCO).
4. **No `public_eval` scoring performed** — intentionally held back until ≥60 human confirmations and stronger within-document hard negatives exist.

---

## 5. Phase 5 — Verification & Files Created

### Tests Executed
- `pytest tests/test_stage05_v2_dataset.py tests/test_human_review_workflow.py -v` → **`12 passed in 0.83s`**
- `scripts/run_stage05_v2.py --train` → **exit `0`** (`185.94s` total exploratory run; log saved to `logs/stage05_v2_exploratory.log`)

### Files Created
1. [scripts/run_stage05_v2.py](scripts/run_stage05_v2.py)
2. [tests/test_stage05_v2_dataset.py](tests/test_stage05_v2_dataset.py)
3. [artifacts/stage05/dataset/v2_ai_assisted/train_pairs_v2.jsonl](artifacts/stage05/dataset/v2_ai_assisted/train_pairs_v2.jsonl)
4. [artifacts/stage05/dataset/v2_ai_assisted/val_pairs_v2.jsonl](artifacts/stage05/dataset/v2_ai_assisted/val_pairs_v2.jsonl)
5. [artifacts/stage05/dataset/v2_ai_assisted/unresolved_pairs.json](artifacts/stage05/dataset/v2_ai_assisted/unresolved_pairs.json)
6. [artifacts/stage05/dataset/v2_ai_assisted/correction_log.json](artifacts/stage05/dataset/v2_ai_assisted/correction_log.json)
7. [artifacts/stage05/dataset/v2_ai_assisted/dataset_manifest.json](artifacts/stage05/dataset/v2_ai_assisted/dataset_manifest.json)
8. [artifacts/stage05/dataset/v2_ai_assisted/AI_LABEL_PROVENANCE.md](artifacts/stage05/dataset/v2_ai_assisted/AI_LABEL_PROVENANCE.md)
9. [artifacts/stage05/v2_ai_assisted/v2_exploratory_results.json](artifacts/stage05/v2_ai_assisted/v2_exploratory_results.json)
10. `artifacts/stage05/v2_ai_assisted/models/config_a_pairwise_val/` *(new exploratory checkpoint)*
11. `artifacts/stage05/v2_ai_assisted/models/config_b_bce_val/` *(new exploratory checkpoint)*
12. [STAGE05_V2_REPORT.md](STAGE05_V2_REPORT.md)

---

## 6. Unmet Requirement & Stop Point

- **Still UNMET:** The assignment's **≥60 genuinely manually checked relevance pairs** requirement (`0 / 60` confirmed). Human review remains available via `.\.venv\Scripts\streamlit.exe run app/review_app.py`.
- **Stopped after Stage 05 v2.** Stage 06 and Stage 07 have **not** been started.
